"""Phase 9 tests: security hardening, rate limiting, PII isolation, caching, and end-to-end flows."""

import asyncio
import json
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import db_manager
from app.core.exceptions import AervanaException
from app.core.rate_limit import SlidingWindowRateLimiter, rate_limiter
from app.core.security import create_access_token
from app.main import create_app
from app.models.ai import ChatPromptRequest
from app.services import ai_service, environment_service
from app.services.external.gemini_client import GeminiClient
from app.services.external.openmeteo_client import OpenMeteoClient


class _SpyGeminiClient(GeminiClient):
    """Test double capturing prompts sent to Gemini while emitting valid structured JSON."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings, client_override=object())
        self.captured_prompts: list[str] = []

    async def generate_structured_json(self, *, system_instruction, user_prompt, response_schema, **_kwargs):
        self.captured_prompts.append(user_prompt)
        return response_schema.model_validate_json(
            json.dumps(
                {
                    "badge": "AQI 142 · Sensitive",
                    "badge_tone": "sensitive",
                    "short_answer": "Keep intense workouts indoors during elevated PM2.5 in your zone.",
                    "environmental_context": "US EPA AQI 142 with PM2.5 at 52.0 µg/m³.",
                    "recommended_actions": ["Prefer metro/transit commute and run HEPA purifier indoors."],
                    "why_it_matters": "Fine PM2.5 penetrates lower airways during sustained exertion.",
                    "follow_up_suggestions": ["What about tonight?"],
                }
            )
        )


def test_production_config_rejects_weak_secrets_none_jwt_and_wildcard_cors() -> None:
    with pytest.raises(ValueError):
        Settings(
            environment="production",
            jwt_secret_key="dev-only-change-in-production-use-32-bytes",
        )

    with pytest.raises(ValueError):
        Settings(
            environment="development",
            jwt_algorithm="none",
        )

    cfg = Settings(
        environment="production",
        jwt_secret_key="a-very-strong-production-secret-over-thirty-two-chars",
        cors_origins="https://aervana.onrender.com, *, http://localhost:5173",
    )
    assert cfg.cors_origin_list == ["https://aervana.onrender.com", "http://localhost:5173"]
    assert "*" not in cfg.cors_origin_list


def test_security_headers_no_store_on_auth_and_error_sanitizer(client: TestClient) -> None:
    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.headers["x-content-type-options"] == "nosniff"
    assert health_res.headers["x-frame-options"] == "DENY"
    assert health_res.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in health_res.headers["permissions-policy"]

    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Security Auditor",
            "email": "sec.audit@example.com",
            "password": "StrongPassword123",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.headers.get("cache-control") == "no-store"
    body = reg_res.json()
    assert "password_hash" not in json.dumps(body)
    token = body["access_token"]

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.headers.get("cache-control") == "no-store"
    assert "password_hash" not in json.dumps(me_res.json())

    # Reject unknown extra fields cleanly & return uniform error envelope without stack traces
    extra_res = client.post(
        "/api/v1/auth/login",
        json={"email": "sec.audit@example.com", "password": "StrongPassword123", "is_admin": True},
    )
    assert extra_res.status_code == 422
    assert extra_res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Traceback" not in extra_res.text


def test_expired_tampered_and_missing_tokens_rejected(client: TestClient, test_settings: Settings) -> None:
    expired_token, _, _ = create_access_token(
        user_id="65f1234567890abcdef12345",
        settings=test_settings,
        expires_delta=timedelta(minutes=-5),
    )
    for bad_header in [None, "Bearer invalid.jwt.token", f"Bearer {expired_token}"]:
        headers = {"Authorization": bad_header} if bad_header else {}
        res = client.get("/api/v1/auth/me", headers=headers)
        assert res.status_code == 401
        assert "error" in res.json()


def test_login_constant_work_dummy_verify_runs_for_unknown_email(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    dummy_calls = 0

    def _spy_dummy(pwd: str) -> None:
        nonlocal dummy_calls
        dummy_calls += 1

    monkeypatch.setattr("app.services.auth_service.dummy_verify_password", _spy_dummy)
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent.user@example.com", "password": "SomePassword1"},
    )
    assert res.status_code == 401
    assert dummy_calls == 1


def test_rate_limiter_enforces_429_and_bounds_buckets(test_db) -> None:
    limiter = SlidingWindowRateLimiter(max_buckets=3)
    for i in range(5):
        limiter.check(f"key-{i}", limit=2, window_seconds=60)
    assert len(limiter._buckets) <= 3

    limiter.check("key-4", limit=2, window_seconds=60)
    with pytest.raises(AervanaException) as exc:
        limiter.check("key-4", limit=2, window_seconds=60)
    assert exc.value.status_code == 429

    # End-to-end router rate limiting check when environment != 'test'
    rate_limiter.reset()
    prod_settings = Settings(
        environment="development",
        mongodb_uri="",
        jwt_secret_key="dev-secret-key-for-rate-limit-verification-only",
        rate_limit_auth_per_minute=2,
        rate_limit_ai_per_minute=2,
    )
    db_manager.set_test_database(test_db)
    app = create_app(settings_override=prod_settings)
    with TestClient(app) as c:
        for _ in range(2):
            c.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
        throttled = c.post(
            "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"}
        )
        assert throttled.status_code == 429
        assert throttled.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    rate_limiter.reset()


def test_ai_prompt_strips_pii_and_validates_bounds(test_db, test_settings: Settings) -> None:
    environment_service.clear_environment_l1_cache()
    spy_client = _SpyGeminiClient(test_settings)
    secret_user = {
        "id": "usr_pii_999",
        "email": "private.family.email@example.com",
        "full_name": "Priya Confidential Sharma",
        "active_location": {
            "name": "South Delhi · Hauz Khas",
            "city": "New Delhi",
            "country": "India",
            "lat": 28.5494,
            "lon": 77.2001,
        },
    }
    resp = asyncio.run(
        ai_service.handle_chat_turn(
            db=test_db,
            settings=test_settings,
            current_user=secret_user,
            payload=ChatPromptRequest(message="How should we plan outdoor exercise today?"),
            gemini_client=spy_client,
        )
    )
    assert resp.assistant_message.ai_provider_status == "gemini_validated"
    assert len(spy_client.captured_prompts) == 1
    sent_prompt = spy_client.captured_prompts[0]
    assert "private.family.email@example.com" not in sent_prompt
    assert "Priya Confidential Sharma" not in sent_prompt
    assert "usr_pii_999" not in sent_prompt


def test_environment_l1_cache_and_single_flight_deduplicate_upstream_calls(
    test_db, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    environment_service.clear_environment_l1_cache()
    fetch_calls = {"aq": 0, "weather": 0, "stations": 0}

    async def _fake_stations(self, lat, lon, radius_km=25, limit=8):
        fetch_calls["stations"] += 1
        await asyncio.sleep(0.05)
        return ("no_stations_nearby", "None within 25 km", [])

    async def _fake_aq(self, lat, lon):
        fetch_calls["aq"] += 1
        await asyncio.sleep(0.05)
        return (
            "ok",
            {
                "current": {"time": "2026-11-29T06:00Z", "pm2_5": 42.0, "pm10": 75.0},
                "hourly": {"time": ["2026-11-29T06:00Z"], "pm2_5": [42.0], "pm10": [75.0]},
            },
        )

    async def _fake_weather(self, lat, lon):
        fetch_calls["weather"] += 1
        await asyncio.sleep(0.05)
        return (
            "ok",
            {
                "current": {
                    "time": "2026-11-29T06:00Z",
                    "temperature_2m": 18.2,
                    "apparent_temperature": 17.8,
                    "relative_humidity_2m": 58,
                    "wind_speed_10m": 7.5,
                    "wind_direction_10m": 290,
                    "precipitation": 0.0,
                    "weather_code": 2,
                },
                "hourly": {"time": []},
            },
        )

    monkeypatch.setattr(
        "app.services.external.openaq_client.OpenAQClient.discover_stations_and_latest",
        _fake_stations,
    )
    monkeypatch.setattr(
        "app.services.external.openmeteo_client.OpenMeteoClient.fetch_air_quality",
        _fake_aq,
    )
    monkeypatch.setattr(
        "app.services.external.openmeteo_client.OpenMeteoClient.fetch_weather",
        _fake_weather,
    )

    async def _run_coalesced() -> tuple[list, object]:
        res_batch = await asyncio.gather(
            *[
                environment_service.get_current_environment(
                    db=test_db,
                    settings=test_settings,
                    lat=28.5494,
                    lon=77.2001,
                    location_name="South Delhi · Hauz Khas",
                )
                for _ in range(4)
            ]
        )
        again_res = await environment_service.get_current_environment(
            db=test_db,
            settings=test_settings,
            lat=28.5494,
            lon=77.2001,
            location_name="South Delhi · Hauz Khas",
        )
        return res_batch, again_res

    results, again = asyncio.run(_run_coalesced())
    assert len(results) == 4
    assert fetch_calls == {"aq": 1, "weather": 1, "stations": 1}
    assert any(not r.diagnostics.cache_hit for r in results)
    assert sum(1 for r in results if r.diagnostics.cache_hit) == 3
    assert again.diagnostics.cache_hit is True


def test_openmeteo_geocoding_24h_cache_prevents_duplicate_http(test_settings: Settings) -> None:
    OpenMeteoClient._GEOCODE_CACHE.clear()
    hits = 0

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal hits
        hits += 1
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "name": "Hyderabad",
                        "admin1": "Telangana",
                        "country": "India",
                        "latitude": 17.385,
                        "longitude": 78.4867,
                    }
                ]
            },
        )

    # First exercise transport-backed path cleanly, then populate cache and verify cache hit without transport
    om_with_mock = OpenMeteoClient(test_settings, transport=httpx.MockTransport(_handler))
    first = asyncio.run(om_with_mock.search_locations("Hyderabad", limit=5))
    assert len(first) == 1
    assert hits == 1

    # Verify live-path cache serves directly without network call when seeded
    om_cached = OpenMeteoClient(test_settings)
    from time import monotonic

    om_cached._GEOCODE_CACHE[("hyderabad", 5)] = (monotonic() + 3600, first)
    second = asyncio.run(om_cached.search_locations("  Hyderabad  ", limit=5))
    assert second == first
    OpenMeteoClient._GEOCODE_CACHE.clear()


def test_full_end_to_end_authenticated_journey(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    environment_service.clear_environment_l1_cache()

    async def _ok_stations(self, lat, lon, radius_km=25, limit=8):
        return ("no_stations_nearby", "Mocked", [])

    async def _ok_aq(self, lat, lon):
        return (
            "ok",
            {
                "current": {"time": "2026-11-29T06:00Z", "pm2_5": 58.0, "pm10": 110.0},
                "hourly": {"time": ["2026-11-29T06:00Z"], "pm2_5": [58.0], "pm10": [110.0]},
            },
        )

    async def _ok_weather(self, lat, lon):
        return (
            "ok",
            {
                "current": {
                    "time": "2026-11-29T06:00Z",
                    "temperature_2m": 15.0,
                    "apparent_temperature": 14.5,
                    "relative_humidity_2m": 66,
                    "wind_speed_10m": 5.2,
                    "wind_direction_10m": 300,
                    "precipitation": 0.0,
                    "weather_code": 45,
                },
                "hourly": {"time": []},
            },
        )

    monkeypatch.setattr(
        "app.services.external.openaq_client.OpenAQClient.discover_stations_and_latest",
        _ok_stations,
    )
    monkeypatch.setattr(
        "app.services.external.openmeteo_client.OpenMeteoClient.fetch_air_quality",
        _ok_aq,
    )
    monkeypatch.setattr(
        "app.services.external.openmeteo_client.OpenMeteoClient.fetch_weather",
        _ok_weather,
    )
    # 1. Register -> JWT token
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "E2E Citizen",
            "email": "e2e.phase9@example.com",
            "password": "E2ePassword123",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Onboarding family profile & preferences
    fam = client.put(
        "/api/v1/profile/family",
        headers=headers,
        json={
            "location": {
                "name": "South Delhi · Hauz Khas",
                "city": "New Delhi",
                "zone": "Hauz Khas",
                "country": "India",
                "lat": 28.5494,
                "lon": 77.2001,
            },
            "family_size": 3,
            "age_groups": ["children", "adults"],
            "home_type": "apartment",
            "work_study_routine": "office_commute",
            "daily_commute": {"distance_km": 16, "days_per_week": 5, "time_window": "morning_peak"},
            "transportation_preference": "petrol_car",
            "outdoor_activity_habits": ["morning_walk"],
            "indoor_air_purifier": {"available": True, "purifier_count": 1, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["low_emission_commute"],
            "complete_onboarding": True,
        },
    )
    assert fam.status_code == 200

    # 3. Generate daily action plan & toggle one item completed
    plan_res = client.get("/api/v1/action-plan/today", headers=headers)
    assert plan_res.status_code == 200
    plan = plan_res.json()
    first_action_id = plan["recommendations"][0]["id"]
    toggle_res = client.patch(
        f"/api/v1/action-plan/{plan['id']}/actions/{first_action_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert toggle_res.status_code == 200
    assert toggle_res.json()["completion_summary"]["completed"] >= 1

    # 4. Ask AI assistant a follow-up question
    chat_res = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "What should my family do today?"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["assistant_message"]["structured"]["short_answer"]

    # 5. Simulate commute shift & verify persistence + history projection
    sim_res = client.post(
        "/api/v1/simulator/calculate",
        headers=headers,
        json={
            "baseline_mode": "petrol_car",
            "alternative_mode": "metro_transit",
            "trip_distance_km": 16,
            "trips_per_week": 5,
            "save_to_history": True,
        },
    )
    assert sim_res.status_code == 200
    assert sim_res.json()["commute_weekly_saved_kg"] == 12.56
    hist_res = client.get("/api/v1/simulator/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1

    # 6. Community overview aggregates completed actions accurately
    comm_res = client.get("/api/v1/community/overview", headers=headers)
    assert comm_res.status_code == 200
    assert comm_res.json()["summary"]["completed_actions_total"] >= 1

    # 7. Logout revokes JWT immediately
    out_res = client.post("/api/v1/auth/logout", headers=headers)
    assert out_res.status_code == 200
    after_logout = client.get("/api/v1/auth/me", headers=headers)
    assert after_logout.status_code == 401
