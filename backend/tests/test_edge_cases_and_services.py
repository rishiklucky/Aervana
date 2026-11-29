"""Expanded edge-case, rate-limit, security header, AQI, emissions & isolation tests."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limit import (
    SlidingWindowRateLimiter,
    enforce_write_rate_limit,
    extract_client_ip,
    rate_limiter,
)
from app.core.exceptions import AervanaException
from app.services.engine.aqi_calculator import (
    classify_aqi,
    compute_sub_index,
    convert_to_epa_target_unit,
)
from app.services.engine.emissions import calculate_lifestyle_impact


def test_rate_limit_proxy_ip_extraction_and_bucket_eviction() -> None:
    req_proxy = SimpleNamespace(
        headers={"x-forwarded-for": "203.0.113.10, 10.0.0.1"},
        client=SimpleNamespace(host="127.0.0.1"),
        url=SimpleNamespace(path="/api/v1/profile/me"),
    )
    req_direct = SimpleNamespace(
        headers={},
        client=SimpleNamespace(host="198.51.100.7"),
        url=SimpleNamespace(path="/api/v1/profile/me"),
    )
    assert extract_client_ip(req_proxy) == "203.0.113.10"
    assert extract_client_ip(req_direct) == "198.51.100.7"

    limiter = SlidingWindowRateLimiter(max_buckets=2)
    limiter.check("k1", limit=1, window_seconds=60)
    limiter.check("k2", limit=1, window_seconds=60)
    limiter.check("k3", limit=1, window_seconds=60)  # Evicts oldest bucket safely
    assert len(limiter._buckets) <= 2

    prod_settings = Settings(
        environment="production",
        jwt_secret_key="production-strong-secret-over-thirty-two-characters",
        rate_limit_ai_per_minute=1,
    )
    try:
        with pytest.raises(AervanaException) as exc:
            for _ in range(65):
                enforce_write_rate_limit(req_proxy, prod_settings)
        assert exc.value.status_code == 429
    finally:
        rate_limiter.reset()


def test_additional_security_headers_present(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert "object-src 'none'" in res.headers["content-security-policy"]
    assert res.headers["cross-origin-opener-policy"] == "same-origin"
    assert res.headers["cross-origin-resource-policy"] == "same-origin"


def test_aqi_additional_pollutants_conversions_and_classification() -> None:
    assert convert_to_epa_target_unit("o3", 100.0, "µg/m³") is not None
    assert compute_sub_index("o3", 70.0, "ppb") == 100
    assert compute_sub_index("no2", 53.0, "ppb") == 50
    assert compute_sub_index("so2", 35.0, "ppb") == 50
    assert compute_sub_index("pm25", 900.0, "µg/m³") == 500
    assert classify_aqi(None).label == "Unavailable"
    assert classify_aqi(310).label == "Hazardous"


def test_emissions_grid_profiles_and_carpool_scaling() -> None:
    renew = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="electric_vehicle",
        trip_distance_km=10.0,
        trips_per_week=10,
        grid_profile="renewables_heavy",
    )
    coal = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="electric_vehicle",
        trip_distance_km=10.0,
        trips_per_week=10,
        grid_profile="coal_heavy",
    )
    assert renew["commute_weekly_saved_kg"] > coal["commute_weekly_saved_kg"]

    carpool_4 = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="carpool",
        trip_distance_km=10.0,
        trips_per_week=10,
        baseline_passengers=1,
        alternative_passengers=4,
        vehicle_size="large_suv",
    )
    assert carpool_4["reduction_pct"] == pytest.approx(75.0, abs=0.5)


def test_simulator_and_community_error_edges_with_cross_user_isolation(client: TestClient) -> None:
    user_a = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Edge A", "email": "edgea@example.com", "password": "CleanAir2026"},
    ).json()
    user_b = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Edge B", "email": "edgeb@example.com", "password": "CleanAir2026"},
    ).json()
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # Simulator 404 & 403 ownership enforcement
    assert client.delete("/api/v1/simulator/missing-id", headers=headers_a).status_code == 404
    sim = client.post(
        "/api/v1/simulator/calculate",
        headers=headers_a,
        json={"baseline_mode": "petrol_car", "alternative_mode": "walking", "trip_distance_km": 4, "trips_per_week": 6, "save_to_history": True},
    ).json()
    assert client.delete(f"/api/v1/simulator/{sim['id']}", headers=headers_b).status_code == 403

    # Community unknown challenge 404 & double-leave recovery
    assert client.post("/api/v1/community/challenges/nonexistent/join", headers=headers_a).status_code == 404
    assert client.post("/api/v1/community/challenges/nonexistent/leave", headers=headers_a).status_code == 404
