"""Phase 3 tests: US EPA AQI math, unit validation, OpenAQ v3 & Open-Meteo parsing, cache & fallbacks."""

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.config import Settings
from app.services.engine.aqi_calculator import (
    calculate_overall_aqi,
    compute_sub_index,
    convert_to_epa_target_unit,
)
from app.services.environment_service import get_current_environment, search_locations
from app.services.external.openaq_client import OpenAQClient
from app.services.external.openmeteo_client import OpenMeteoClient


def test_epa_2024_pm25_breakpoints_and_categories() -> None:
    assert compute_sub_index("pm25", 0.0, "µg/m³") == 0
    assert compute_sub_index("pm25", 9.0, "µg/m³") == 50
    assert compute_sub_index("pm25", 9.1, "µg/m³") == 51
    assert compute_sub_index("pm25", 35.4, "µg/m³") == 100
    assert compute_sub_index("pm25", 35.5, "µg/m³") == 101
    assert compute_sub_index("pm25", 55.4, "µg/m³") == 150
    assert compute_sub_index("pm25", 55.5, "µg/m³") == 151
    assert compute_sub_index("pm25", 225.4, "µg/m³") == 300
    assert compute_sub_index("pm25", 325.4, "µg/m³") == 500


def test_unit_validation_conversions_and_invalid_rejections() -> None:
    # 0.0504 mg/m³ PM2.5 == 50.4 µg/m³ -> Sensitive sub-index
    assert convert_to_epa_target_unit("pm25", 0.0504, "mg/m³") == pytest.approx(50.4)
    assert compute_sub_index("pm25", 0.0504, "mg/m³") == compute_sub_index("pm25", 50.4, "µg/m³")

    # CO: 1.145 mg/m³ == 1.0 ppm
    assert convert_to_epa_target_unit("co", 1.145, "mg/m³") == pytest.approx(1.0)
    assert convert_to_epa_target_unit("co", 1145.0, "µg/m³") == pytest.approx(1.0)

    # Reject invalid values and units
    assert compute_sub_index("pm25", -5.0, "µg/m³") is None
    assert compute_sub_index("pm25", float("nan"), "µg/m³") is None
    assert compute_sub_index("pm25", 20.0, "unknown_unit") is None
    assert compute_sub_index("pm25", None, "µg/m³") is None


def test_overall_aqi_distinguishes_dominant_pollutant_and_missing_inputs() -> None:
    result = calculate_overall_aqi(
        {
            "pm25": (50.4, "µg/m³"),
            "pm10": (92.0, "µg/m³"),
            "no2": (28.1, "µg/m³"),
            "co": (None, "mg/m³"),
        }
    )
    assert result["dominant_pollutant"] == "pm25"
    assert result["value"] == result["sub_indices"]["pm25"]
    assert 101 <= result["value"] <= 150
    assert result["category"] == "Unhealthy for Sensitive Groups"
    assert "co" not in result["sub_indices"]

    empty = calculate_overall_aqi({"pm25": (None, "µg/m³")})
    assert empty["value"] is None
    assert empty["category"] == "Unavailable"


def test_openaq_v3_station_discovery_missing_coords_and_freshness() -> None:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stale_iso = (datetime.now(timezone.utc) - timedelta(hours=10)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/locations"):
            return httpx.Response(
                200,
                headers={"x-ratelimit-limit": "60", "x-ratelimit-remaining": "59"},
                json={
                    "results": [
                        {
                            "id": 101,
                            "name": "Hauz Khas CPCB",
                            "locality": "South Delhi",
                            "country": {"name": "India"},
                            "provider": {"name": "CPCB"},
                            "owner": {"name": "CPCB"},
                            "coordinates": {"latitude": 28.55, "longitude": 77.20},
                            "sensors": [
                                {"id": 1, "parameter": {"name": "pm25", "units": "µg/m³", "displayName": "PM2.5"}},
                                {"id": 2, "parameter": {"name": "co", "units": "mg/m³", "displayName": "CO"}},
                            ],
                        },
                        {
                            "id": 999,
                            "name": "Broken Station",
                            "coordinates": {"latitude": 999.0, "longitude": 77.2},
                            "sensors": [],
                        },
                    ]
                },
            )
        if request.url.path.endswith("/locations/101/latest"):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"sensorsId": 1, "value": 42.5, "datetime": {"utc": now_iso}},
                        {"sensorsId": 2, "value": 1.2, "datetime": {"utc": stale_iso}},
                    ]
                },
            )
        return httpx.Response(404)

    settings = Settings(environment="test", openaq_api_key="test-openaq-key")
    client = OpenAQClient(settings, transport=httpx.MockTransport(handler))
    status_code, _, stations = asyncio.run(client.discover_stations_and_latest(28.5494, 77.2001))

    assert status_code == "ok"
    assert len(stations) == 1  # Broken coordinate station filtered out
    assert stations[0]["name"] == "Hauz Khas CPCB"
    pm25_item = next(m for m in stations[0]["measurements"] if m["parameter"] == "pm25")
    co_item = next(m for m in stations[0]["measurements"] if m["parameter"] == "co")
    assert pm25_item["value"] == 42.5
    assert pm25_item["is_stale"] is False
    assert co_item["is_stale"] is True
    assert client.last_rate_limit["remaining"] == "59"


def test_openaq_without_key_returns_honest_status_and_no_fake_stations() -> None:
    settings = Settings(environment="test", openaq_api_key="")
    client = OpenAQClient(settings)
    status_code, msg, stations = asyncio.run(client.discover_stations_and_latest(28.5494, 77.2001))
    assert status_code == "api_key_required"
    assert "OPENAQ_API_KEY" in msg
    assert stations == []


def test_environment_orchestration_caches_and_handles_stale_fallback(test_db) -> None:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
    calls = {"aq": 0, "weather": 0}

    def om_handler(request: httpx.Request) -> httpx.Response:
        if "air-quality" in str(request.url):
            calls["aq"] += 1
            return httpx.Response(
                200,
                json={
                    "current": {
                        "time": now_iso,
                        "pm2_5": 38.2,
                        "pm10": 71.0,
                        "nitrogen_dioxide": 24.5,
                        "sulphur_dioxide": 8.0,
                        "ozone": 41.0,
                        "carbon_monoxide": None,  # simulated missing CO reading
                    },
                    "hourly": {
                        "time": [now_iso],
                        "pm2_5": [38.2],
                        "pm10": [71.0],
                        "nitrogen_dioxide": [24.5],
                        "ozone": [41.0],
                    },
                },
            )
        calls["weather"] += 1
        return httpx.Response(
            200,
            json={
                "current": {
                    "time": now_iso,
                    "temperature_2m": 16.4,
                    "apparent_temperature": 15.8,
                    "relative_humidity_2m": 62,
                    "precipitation": 0.0,
                    "weather_code": 2,
                    "wind_speed_10m": 8.2,
                    "wind_direction_10m": 315.0,
                },
                "hourly": {
                    "time": [now_iso],
                    "temperature_2m": [16.4],
                    "relative_humidity_2m": [62],
                    "precipitation": [0.0],
                    "wind_speed_10m": [8.2],
                    "wind_direction_10m": [315.0],
                },
            },
        )

    settings = Settings(environment="test", openaq_api_key="", env_cache_ttl_minutes=20)
    aq_client = OpenAQClient(settings)
    om_client = OpenMeteoClient(settings, transport=httpx.MockTransport(om_handler))

    # First call: live fetch + populates MongoDB cache
    snap1 = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=28.5494,
            lon=77.2001,
            location_name="South Delhi · Hauz Khas",
            openaq_client=aq_client,
            openmeteo_client=om_client,
        )
    )
    assert snap1.diagnostics.cache_hit is False
    assert snap1.diagnostics.is_stale is False
    assert snap1.aqi.dominant_pollutant == "pm25"
    assert snap1.weather.wind_compass == "NW"
    co_card = next(p for p in snap1.pollutants if p.parameter == "co")
    assert co_card.is_available is False
    assert co_card.value is None
    assert calls["aq"] == 1

    # Second call within TTL: served directly from MongoDB cache (0 extra upstream calls)
    snap2 = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=28.5494,
            lon=77.2001,
            location_name="South Delhi · Hauz Khas",
            openaq_client=aq_client,
            openmeteo_client=om_client,
        )
    )
    assert snap2.diagnostics.cache_hit is True
    assert calls["aq"] == 1

    # Third call forced refresh when upstream fails -> graceful stale cache fallback
    def failing_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    failing_om = OpenMeteoClient(settings, transport=httpx.MockTransport(failing_handler))
    snap3 = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=28.5494,
            lon=77.2001,
            location_name="South Delhi · Hauz Khas",
            force_refresh=True,
            openaq_client=aq_client,
            openmeteo_client=failing_om,
        )
    )
    assert snap3.diagnostics.is_stale is True
    assert snap3.diagnostics.cache_hit is True


def test_invalid_location_search_and_invalid_coordinates(client) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Env User", "email": "env@example.com", "password": "CleanAir2026"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Invalid coordinates rejected via Pydantic 422
    bad_coords = client.get("/api/v1/environment/current?lat=120&lon=77", headers=headers)
    assert bad_coords.status_code == 422
    assert bad_coords.json()["error"]["code"] == "VALIDATION_ERROR"

    # Empty/too short geocoding query rejected via 422
    short_q = client.get("/api/v1/locations/search?q=a", headers=headers)
    assert short_q.status_code == 422

    # Unmatched location query returns 404 LOCATION_NOT_FOUND
    def empty_geo(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    settings = Settings(environment="test")
    om = OpenMeteoClient(settings, transport=httpx.MockTransport(empty_geo))
    with pytest.raises(Exception) as exc_info:
        asyncio.run(search_locations("NowhereCityXYZ", settings, openmeteo_client=om))
    assert getattr(exc_info.value, "status_code", None) == 404

    # Public methodology endpoint returns documented breakpoints
    meth = client.get("/api/v1/meta/aqi-methodology")
    assert meth.status_code == 200
    assert "pm25" in meth.json()["breakpoints"]


def test_partial_openmeteo_429_preserves_cached_weather_and_heals_without_20m_lockout(test_db) -> None:
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:00")
    now_utc_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    def openaq_ok_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/locations"):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": 201,
                            "name": "Jubilee Hills CPCB",
                            "locality": "Hyderabad",
                            "country": {"name": "India"},
                            "provider": {"name": "CPCB"},
                            "coordinates": {"latitude": 17.43, "longitude": 78.41},
                            "sensors": [
                                {"id": 11, "parameter": {"name": "pm25", "units": "µg/m³", "displayName": "PM2.5"}},
                            ],
                        }
                    ]
                },
            )
        if request.url.path.endswith("/locations/201/latest"):
            return httpx.Response(
                200,
                json={"results": [{"sensorsId": 11, "value": 48.0, "datetime": {"utc": now_utc_iso}}]},
            )
        return httpx.Response(404)

    def om_ok_handler(request: httpx.Request) -> httpx.Response:
        if "air-quality" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "current": {
                        "time": now_iso,
                        "pm2_5": 45.0,
                        "pm10": 82.0,
                        "nitrogen_dioxide": 21.0,
                        "sulphur_dioxide": 7.5,
                        "ozone": 38.0,
                        "carbon_monoxide": 520.0,
                    },
                    "hourly": {
                        "time": [now_iso],
                        "pm2_5": [45.0],
                        "pm10": [82.0],
                        "nitrogen_dioxide": [21.0],
                        "ozone": [38.0],
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "current": {
                    "time": now_iso,
                    "temperature_2m": 26.5,
                    "apparent_temperature": 27.1,
                    "relative_humidity_2m": 54,
                    "precipitation": 0.0,
                    "weather_code": 1,
                    "wind_speed_10m": 11.4,
                    "wind_direction_10m": 90.0,
                },
                "hourly": {
                    "time": [now_iso],
                    "temperature_2m": [26.5],
                    "relative_humidity_2m": [54],
                    "precipitation": [0.0],
                    "wind_speed_10m": [11.4],
                    "wind_direction_10m": [90.0],
                },
            },
        )

    settings = Settings(environment="test", openaq_api_key="test-key", env_cache_ttl_minutes=20)
    aq_client = OpenAQClient(settings, transport=httpx.MockTransport(openaq_ok_handler))
    om_ok = OpenMeteoClient(settings, transport=httpx.MockTransport(om_ok_handler))

    # 1. Seed valid snapshot (OpenAQ + Open-Meteo AQ + Open-Meteo Weather)
    seed = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=17.38,
            lon=78.46,
            location_name="Hyderabad · Jubilee Hills",
            openaq_client=aq_client,
            openmeteo_client=om_ok,
        )
    )
    assert seed.weather.is_available is True
    assert len(seed.trend_24h) == 1
    assert len(seed.trend_7d) == 1

    # 2. Simulate Render scenario: OpenAQ stays OK while Open-Meteo returns 429 rate_limited
    def om_429_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "10"})

    om_429 = OpenMeteoClient(settings, transport=httpx.MockTransport(om_429_handler))
    partial = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=17.38,
            lon=78.46,
            location_name="Hyderabad · Jubilee Hills",
            force_refresh=True,
            openaq_client=aq_client,
            openmeteo_client=om_429,
        )
    )
    assert partial.diagnostics.openaq_status == "ok"
    assert partial.diagnostics.openmeteo_aq_status == "rate_limited"
    assert partial.diagnostics.openmeteo_weather_status == "rate_limited"
    assert partial.diagnostics.is_stale is True
    assert partial.weather.is_available is True
    assert partial.weather.temperature_c == 26.5
    assert len(partial.trend_24h) == 1
    assert len(partial.trend_7d) == 1
    assert (partial.diagnostics.expires_at - partial.diagnostics.fetched_at) <= timedelta(seconds=90)

    # 3. Cold-start partial failure on new zone uses 60s TTL & heals automatically after 61s
    cold_partial = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=12.97,
            lon=77.59,
            location_name="Bengaluru",
            openaq_client=aq_client,
            openmeteo_client=om_429,
        )
    )
    assert cold_partial.weather.is_available is False
    assert cold_partial.trend_24h == []
    assert (cold_partial.diagnostics.expires_at - cold_partial.diagnostics.fetched_at) <= timedelta(seconds=90)

    # Simulate legacy 20-minute poisoned expiry + 65s age -> must bypass stale broken cache and heal
    test_db["environmental_snapshots"].update_one(
        {"location_key": cold_partial.location_key},
        {
            "$set": {
                "fetched_at": now - timedelta(seconds=65),
                "expires_at": now + timedelta(minutes=19),
            }
        },
    )
    healed = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=12.97,
            lon=77.59,
            location_name="Bengaluru",
            openaq_client=aq_client,
            openmeteo_client=om_ok,
        )
    )
    assert healed.diagnostics.cache_hit is False
    assert healed.diagnostics.openmeteo_weather_status == "ok"
    assert healed.weather.is_available is True
    assert len(healed.trend_24h) == 1


def test_openmeteo_429_transient_retry_and_geocoding_retry() -> None:
    calls = {"weather": 0, "geo": 0}

    def retry_handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" in str(request.url) or "search" in str(request.url):
            calls["geo"] += 1
            if calls["geo"] == 1:
                return httpx.Response(429)
            return httpx.Response(
                200,
                json={"results": [{"name": "Hyderabad", "admin1": "Telangana", "country": "India", "latitude": 17.385, "longitude": 78.4867}]},
            )
        calls["weather"] += 1
        if calls["weather"] == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 25.0}})

    settings = Settings(environment="test")
    om = OpenMeteoClient(settings, transport=httpx.MockTransport(retry_handler))
    status_code, payload = asyncio.run(om.fetch_weather(17.385, 78.4867))
    assert status_code == "ok"
    assert payload is not None
    assert calls["weather"] == 2

    places = asyncio.run(search_locations("Hyderabad", settings, openmeteo_client=om))
    assert len(places) == 1
    assert places[0]["city"] == "Hyderabad"
    assert calls["geo"] == 2


def test_action_plan_self_heals_when_weather_recovers(test_db) -> None:
    from app.services.action_plan_service import get_or_create_today_plan
    from app.models.environment import EnvironmentalSnapshotResponse

    user_doc = {
        "id": "heal-user-1",
        "full_name": "Recovery Tester",
        "email": "heal@example.com",
        "active_location": {"name": "Hyderabad", "city": "Hyderabad", "country": "India", "lat": 17.38, "lon": 78.46},
    }
    now = datetime.now(timezone.utc)
    settings = Settings(environment="test", gemini_api_key="")

    base_payload = {
        "location_key": "17.38_78.46",
        "location_name": "Hyderabad",
        "lat": 17.38,
        "lon": 78.46,
        "aqi": {
            "value": 120,
            "category": "Unhealthy for Sensitive Groups",
            "tier": 2,
            "severity": "sensitive",
            "dominant_pollutant": "pm25",
            "sub_indices": {"pm25": 120},
            "guidance": "Limit exertion.",
            "standard": "US EPA 2024",
        },
        "pollutants": [
            {"parameter": "pm25", "display_name": "PM2.5", "value": 43.0, "unit": "µg/m³", "sub_index_aqi": 120, "category": "USG", "severity": "sensitive", "is_available": True, "is_stale": False, "measured_at": now, "freshness_minutes": 5, "source": "CPCB", "source_type": "station_measured", "description": "Fine particles"}
        ],
        "weather": {
            "temperature_c": None,
            "weather_label": "Weather telemetry unavailable",
            "source": "Open-Meteo Weather Forecast API (CC BY 4.0)",
            "is_available": False,
            "hourly_forecast": [],
        },
        "stations": [],
        "trend_24h": [],
        "trend_7d": [],
        "diagnostics": {
            "openaq_status": "ok",
            "openaq_message": "OK",
            "openmeteo_aq_status": "rate_limited",
            "openmeteo_weather_status": "rate_limited",
            "cache_hit": False,
            "is_stale": False,
            "fetched_at": now,
            "expires_at": now + timedelta(seconds=60),
            "attributions": [],
        },
    }
    degraded_snap = EnvironmentalSnapshotResponse(**base_payload)
    plan1 = asyncio.run(
        get_or_create_today_plan(
            db=test_db,
            settings=settings,
            current_user=user_doc,
            snapshot_override=degraded_snap,
        )
    )
    assert plan1.supporting_environmental_info.temperature_c is None
    assert plan1.data_freshness.status == "partial"

    healed_payload = dict(base_payload)
    healed_payload["weather"] = {
        "temperature_c": 27.4,
        "apparent_temperature_c": 28.0,
        "humidity_pct": 52,
        "wind_speed_kmh": 10.5,
        "wind_direction_deg": 90.0,
        "wind_compass": "E",
        "precipitation_mm": 0.0,
        "weather_code": 1,
        "weather_label": "Mainly clear",
        "measured_at": now,
        "freshness_minutes": 2,
        "source": "Open-Meteo",
        "is_available": True,
        "hourly_forecast": [],
    }
    healed_snap = EnvironmentalSnapshotResponse(**healed_payload)
    plan2 = asyncio.run(
        get_or_create_today_plan(
            db=test_db,
            settings=settings,
            current_user=user_doc,
            snapshot_override=healed_snap,
        )
    )
    assert plan2.supporting_environmental_info.temperature_c == 27.4


def test_metno_weather_nominatim_geocode_and_openaq_hours_fallback(test_db) -> None:
    now = datetime.now(timezone.utc)
    hour_iso = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def openmeteo_429(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "10"})

    def backup_handler(req: httpx.Request) -> httpx.Response:
        if "met.no" in str(req.url):
            assert "Aervana" in req.headers.get("user-agent", "")
            return httpx.Response(
                200,
                json={
                    "properties": {
                        "timeseries": [
                            {
                                "time": now.strftime("%Y-%m-%dT%H:00:00Z"),
                                "data": {
                                    "instant": {
                                        "details": {
                                            "air_temperature": 24.5,
                                            "relative_humidity": 46.0,
                                            "wind_speed": 2.5,
                                            "wind_from_direction": 180.0,
                                        }
                                    },
                                    "next_1_hours": {
                                        "summary": {"symbol_code": "fair_day"},
                                        "details": {"precipitation_amount": 0.0},
                                    },
                                },
                            },
                            {
                                "time": (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:00:00Z"),
                                "data": {
                                    "instant": {"details": {"air_temperature": 25.0, "relative_humidity": 44.0, "wind_speed": 3.0, "wind_from_direction": 185.0}},
                                    "next_1_hours": {"details": {"precipitation_amount": 0.0}},
                                },
                            },
                        ]
                    }
                },
            )
        return httpx.Response(
            200,
            json=[
                {
                    "display_name": "Hyderabad, Telangana, India",
                    "lat": "17.3840",
                    "lon": "78.4564",
                    "address": {"city": "Hyderabad", "state": "Telangana", "country": "India"},
                }
            ],
        )

    def openaq_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/locations"):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": 501,
                            "name": "Somajiguda TSPCB",
                            "locality": "Hyderabad",
                            "country": {"name": "India"},
                            "provider": {"name": "CPCB"},
                            "coordinates": {"latitude": 17.42, "longitude": 78.45},
                            "sensors": [
                                {"id": 9001, "parameter": {"name": "pm25", "units": "µg/m³", "displayName": "PM2.5"}},
                            ],
                        }
                    ]
                },
            )
        if req.url.path.endswith("/locations/501/latest"):
            return httpx.Response(
                200,
                json={"results": [{"sensorsId": 9001, "value": 31.2, "datetime": {"utc": hour_iso}}]},
            )
        if req.url.path.endswith("/sensors/9001/hours"):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"value": 28.5, "period": {"datetimeFrom": {"utc": hour_iso}}},
                        {"value": 31.2, "period": {"datetimeFrom": {"utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}}},
                    ]
                },
            )
        return httpx.Response(404)

    settings = Settings(environment="test", openaq_api_key="test-key")
    om_with_backup = OpenMeteoClient(
        settings,
        transport=httpx.MockTransport(openmeteo_429),
        backup_transport=httpx.MockTransport(backup_handler),
    )
    aq_client = OpenAQClient(settings, transport=httpx.MockTransport(openaq_handler))

    # Nominatim fallback when Open-Meteo geocoding hits 429
    places = asyncio.run(search_locations("Hyderabad", settings, openmeteo_client=om_with_backup))
    assert len(places) == 1
    assert places[0]["source"] == "OpenStreetMap Nominatim"

    # Cold start with Open-Meteo 429 -> MET Norway live weather + OpenAQ /hours trend curves!
    snap = asyncio.run(
        get_current_environment(
            db=test_db,
            settings=settings,
            lat=17.384,
            lon=78.4564,
            location_name="Hyderabad · Telangana",
            openaq_client=aq_client,
            openmeteo_client=om_with_backup,
        )
    )
    assert snap.weather.is_available is True
    assert snap.weather.temperature_c == 24.5
    assert snap.weather.wind_speed_kmh == 9.0
    assert "MET Norway" in snap.weather.source
    assert len(snap.trend_24h) >= 1
    assert len(snap.trend_7d) >= 1

    # Verify retain_until is stored separately (~7 days) so cache doc survives past expires_at for stale fallback
    stored = test_db["environmental_snapshots"].find_one({"location_key": snap.location_key})
    assert stored is not None
    assert stored["retain_until"] > now + timedelta(days=6)
