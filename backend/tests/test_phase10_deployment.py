"""Phase 10 tests: single-web-service React SPA static hosting, routing, and security isolation."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_single_service_serves_spa_assets_and_deep_routes_while_isolating_api(
    tmp_path: Path,
) -> None:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body><div id='root'>Aervana SPA</div></body></html>")
    (assets_dir / "app.js").write_text("console.log('aervana');")

    test_settings = Settings(
        environment="test",
        mongodb_uri="",
        cors_origins="https://aervana.onrender.com",
    )
    app = create_app(settings_override=test_settings, frontend_dist_dir=dist_dir)

    with TestClient(app) as client:
        # Root & SPA deep route return index.html cleanly
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "Aervana SPA" in root_res.text

        deep_res = client.get("/dashboard")
        assert deep_res.status_code == 200
        assert "Aervana SPA" in deep_res.text

        # Static bundle assets served cleanly
        asset_res = client.get("/assets/app.js")
        assert asset_res.status_code == 200
        assert "aervana" in asset_res.text

        # Real backend API routes & unknown /api/v1/* 404 still work cleanly
        health_res = client.get("/api/v1/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "ok"

        missing_api = client.get("/api/v1/does-not-exist")
        assert missing_api.status_code == 404
        assert missing_api.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_backend_root_falls_back_to_json_when_dist_missing(tmp_path: Path) -> None:
    empty_dist = tmp_path / "missing-dist"
    test_settings = Settings(environment="test", mongodb_uri="")
    app = create_app(settings_override=test_settings, frontend_dist_dir=empty_dist)

    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert res.json()["app"] == "Aervana"
        assert res.json()["tagline"] == "Breathe Better. Live Brighter."
