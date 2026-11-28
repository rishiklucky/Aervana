"""Phase 1 foundation tests for FastAPI boot, health, bootstrap metadata, CORS, and errors."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_client() -> TestClient:
    test_settings = Settings(
        environment="test",
        mongodb_uri="",
        cors_origins="http://localhost:5173",
    )
    app = create_app(settings_override=test_settings)
    return TestClient(app)


def test_health_endpoint_returns_ok_and_security_headers() -> None:
    with _make_client() as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "Aervana"
    assert payload["database"]["status"] == "not_configured"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_bootstrap_metadata_endpoint() -> None:
    with _make_client() as client:
        response = client.get("/api/v1/meta/bootstrap")
    assert response.status_code == 200
    payload = response.json()
    assert payload["tagline"] == "Breathe Better. Live Brighter."
    assert payload["aqi_standard"] == "US EPA 40 CFR Part 58 Appendix G"
    assert payload["integrations"]["openmeteo_available"] is True


def test_cors_allows_configured_frontend_origin() -> None:
    with _make_client() as client:
        response = client.get(
            "/api/v1/health",
            headers={"Origin": "http://localhost:5173"},
        )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_not_found_uses_uniform_error_envelope() -> None:
    with _make_client() as client:
        response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    payload = response.json()
    assert "error" in payload
    assert payload["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert isinstance(payload["error"]["message"], str)
