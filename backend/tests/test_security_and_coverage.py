"""Security header hardening and expanded backend module coverage tests."""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.environment import EnvironmentalSnapshotResponse
from app.services import ai_service
from app.services.engine.context_processor import build_decision_context
from app.services.engine.env_validator import evaluate_environmental_context
from app.services.external.openaq_client import OpenAQClient


def test_production_mode_adds_csp_hsts_and_disables_swagger_docs(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("<html><body>Aervana</body></html>")

    prod_settings = Settings(
        environment="production",
        jwt_secret_key="production-strong-secret-over-thirty-two-characters",
        cors_origins="https://aervana.onrender.com",
        mongodb_uri="",
    )
    app = create_app(settings_override=prod_settings, frontend_dist_dir=dist_dir)

    with TestClient(app) as prod_client:
        health = prod_client.get("/api/v1/health")
        assert health.status_code == 200
        assert "default-src 'self'" in health.headers["content-security-policy"]
        assert "max-age=31536000" in health.headers["strict-transport-security"]
        assert health.headers["x-permitted-cross-domain-policies"] == "none"

        api_meta = prod_client.get("/api")
        assert api_meta.status_code == 200
        assert "docs" not in api_meta.json()

        for disabled_path in ("/docs", "/redoc", "/openapi.json"):
            resp = prod_client.get(disabled_path)
            assert resp.status_code == 404


def test_openaq_client_handles_auth_rate_limit_and_server_errors() -> None:
    def handler_401(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    def handler_429_loc(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    def handler_502(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(502)

    def handler_429_latest(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/locations"):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": 77,
                            "name": "Test Monitor",
                            "coordinates": {"latitude": 17.4, "longitude": 78.4},
                            "sensors": [{"id": 1, "parameter": {"name": "pm25", "units": "µg/m³"}}],
                        }
                    ]
                },
            )
        return httpx.Response(429)

    settings = Settings(environment="test", openaq_api_key="test-key")
    for fn, expected in [
        (handler_401, "invalid_api_key"),
        (handler_429_loc, "rate_limited"),
        (handler_502, "upstream_error"),
        (handler_429_latest, "rate_limited"),
    ]:
        client = OpenAQClient(settings, transport=httpx.MockTransport(fn))
        status_code, _, stations = asyncio.run(client.discover_stations_and_latest(17.4, 78.4))
        assert status_code == expected
        assert stations == []


def test_profile_routes_and_user_isolation(client: TestClient) -> None:
    user_a = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Profile User A", "email": "profa@example.com", "password": "CleanAir2026"},
    ).json()
    user_b = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Profile User B", "email": "profb@example.com", "password": "CleanAir2026"},
    ).json()
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    me = client.get("/api/v1/profile/me", headers=headers_a)
    assert me.status_code == 200
    assert me.json()["email"] == "profa@example.com"

    patched = client.patch(
        "/api/v1/profile/me",
        headers=headers_a,
        json={"full_name": "Profile Updated A"},
    )
    assert patched.status_code == 200
    assert patched.json()["full_name"] == "Profile Updated A"

    fam_get = client.get("/api/v1/profile/family", headers=headers_a)
    assert fam_get.status_code == 200
    pref_get = client.get("/api/v1/profile/preferences", headers=headers_a)
    assert pref_get.status_code == 200

    # Cross-user reads must be rejected with 403
    user_a_id = user_a["user"]["id"]
    assert client.get(f"/api/v1/profile/family/{user_a_id}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/profile/preferences/{user_a_id}", headers=headers_b).status_code == 403


def test_ai_deterministic_topic_handlers_cover_science_smog_commute_and_ventilation() -> None:
    now = datetime.now(timezone.utc)
    snapshot = EnvironmentalSnapshotResponse(
        location_key="17.38_78.46",
        location_name="Hyderabad",
        lat=17.38,
        lon=78.46,
        aqi={
            "value": 38,
            "category": "Good",
            "tier": 0,
            "severity": "good",
            "dominant_pollutant": "pm25",
            "sub_indices": {"pm25": 38},
            "guidance": "Enjoy outdoor activities.",
            "standard": "US EPA 2024",
        },
        pollutants=[
            {
                "parameter": "pm25",
                "display_name": "PM2.5",
                "value": 8.0,
                "unit": "µg/m³",
                "sub_index_aqi": 38,
                "category": "Good",
                "severity": "good",
                "is_available": True,
                "is_stale": False,
                "measured_at": now,
                "freshness_minutes": 4,
                "source": "OpenAQ",
                "source_type": "station_measured",
                "description": "Fine particles",
            }
        ],
        weather={
            "temperature_c": 22.0,
            "humidity_pct": 50,
            "wind_speed_kmh": 14.0,
            "wind_compass": "E",
            "precipitation_mm": 0.0,
            "weather_label": "Clear",
            "measured_at": now,
            "freshness_minutes": 4,
            "source": "Open-Meteo",
            "is_available": True,
            "hourly_forecast": [],
        },
        stations=[],
        trend_24h=[],
        trend_7d=[],
        diagnostics={
            "openaq_status": "ok",
            "openaq_message": "OK",
            "openmeteo_aq_status": "ok",
            "openmeteo_weather_status": "ok",
            "cache_hit": False,
            "is_stale": False,
            "fetched_at": now,
            "expires_at": now + timedelta(minutes=20),
            "attributions": [],
        },
    )
    env_ctx = evaluate_environmental_context(snapshot)
    user_ctx = build_decision_context(
        user={
            "id": "u-topic",
            "active_location": {"name": "Hyderabad", "city": "Hyderabad", "country": "India", "lat": 17.38, "lon": 78.46},
        },
        family_profile={
            "family_size": 2,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "remote",
            "daily_commute": {"distance_km": 0, "days_per_week": 0, "time_window": "midday"},
            "transportation_preference": "walking",
            "outdoor_activity_habits": ["morning_walk"],
            "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["energy_efficiency"],
        },
        preferences={"temperature_unit": "celsius", "aqi_alert_threshold": 100},
        env_ctx=env_ctx,
    )

    pm_reply = ai_service._build_deterministic_reply(
        question="Why is PM2.5 harmful?",
        previous_messages=[],
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        plan_items=[],
    )
    assert "Fine Particulate Guide" in pm_reply.badge

    smog_reply = ai_service._build_deterministic_reply(
        question="How should I plan winter smog days?",
        previous_messages=[],
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        plan_items=[],
    )
    assert "Smog" in smog_reply.badge

    vent_reply = ai_service._build_deterministic_reply(
        question="How can I improve indoor air quality?",
        previous_messages=[],
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        plan_items=[],
    )
    assert "Ventilation" in vent_reply.badge

    wfh_commute = ai_service._build_deterministic_reply(
        question="What commute alternative saves emissions?",
        previous_messages=[],
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        plan_items=[],
    )
    assert "Remote Routine" in wfh_commute.badge
