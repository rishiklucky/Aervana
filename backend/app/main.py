"""FastAPI application entry point and factory."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.core.exceptions import register_exception_handlers


class SecurityHeadersMiddleware:
    """Pure ASGI middleware applying hardened HTTP security headers across all routes."""

    _CSP_POLICY = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https://*.tile.openstreetmap.org; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )

    def __init__(self, app, is_production: bool = False) -> None:
        """Store wrapped ASGI callable and production flag."""
        self.app = app
        self.is_production = is_production

    async def __call__(self, scope, receive, send) -> None:
        """Intercept HTTP responses to inject hardened browser security headers."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                path = scope.get("path", "")
                extra_headers = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"geolocation=(), microphone=(), camera=()"),
                    (b"x-permitted-cross-domain-policies", b"none"),
                    (b"cross-origin-opener-policy", b"same-origin"),
                    (b"cross-origin-resource-policy", b"same-origin"),
                ]
                if not path.startswith(("/docs", "/redoc")):
                    extra_headers.append((b"content-security-policy", self._CSP_POLICY.encode("ascii")))
                if self.is_production:
                    extra_headers.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )
                if "/api/v1/auth" in path or "/api/v1/profile" in path:
                    extra_headers.append((b"cache-control", b"no-store"))
                headers.extend(extra_headers)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    db_manager.connect(settings)
    try:
        yield
    finally:
        db_manager.close()


_DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(
    settings_override: Settings | None = None,
    frontend_dist_dir: Path | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = settings_override or get_settings()
    _configure_logging(settings.log_level)

    is_production = settings.environment == "production"
    app = FastAPI(
        title=f"{settings.app_name} API",
        description="Environmental intelligence & lifestyle assistant backend.",
        version=settings.app_version,
        lifespan=lifespan,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.settings = settings
    if settings_override is not None:
        app.dependency_overrides[get_settings] = lambda: settings

    app.add_middleware(SecurityHeadersMiddleware, is_production=is_production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/api", tags=["System"], summary="API service metadata")
    async def api_root() -> dict:
        payload = {
            "app": settings.app_name,
            "tagline": "Breathe Better. Live Brighter.",
            "health": f"{settings.api_v1_prefix}/health",
        }
        if not is_production:
            payload["docs"] = "/docs"
        return payload

    dist_root = (frontend_dist_dir or _DEFAULT_FRONTEND_DIST).resolve()
    index_html = dist_root / "index.html"

    if index_html.is_file():
        assets_dir = dist_root / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            rel_path = full_path.lstrip("/")
            if (
                rel_path == "api"
                or rel_path.startswith("api/")
                or rel_path in {"docs", "redoc", "openapi.json"}
            ):
                raise HTTPException(status_code=404, detail="Endpoint not found.")

            if rel_path:
                candidate = (dist_root / rel_path).resolve()
                if candidate.is_relative_to(dist_root) and candidate.is_file():
                    return FileResponse(candidate)

            return FileResponse(index_html, headers={"Cache-Control": "no-cache"})
    else:

        @app.get("/", tags=["System"], summary="Service root")
        async def service_root() -> dict:
            payload = {
                "app": settings.app_name,
                "tagline": "Breathe Better. Live Brighter.",
                "health": f"{settings.api_v1_prefix}/health",
            }
            if not is_production:
                payload["docs"] = "/docs"
            return payload

    return app


app = create_app()
