"""Health and bootstrap metadata endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.models.common import (
    BootstrapMetaResponse,
    DatabaseStatus,
    HealthResponse,
    IntegrationReadiness,
)

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Backend health check")
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service uptime and non-secret database connection readiness."""
    db_state = db_manager.health_status()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=DatabaseStatus(**db_state),
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/meta/bootstrap",
    response_model=BootstrapMetaResponse,
    summary="Frontend bootstrap & standards metadata",
)
async def bootstrap_metadata(
    settings: Settings = Depends(get_settings),
) -> BootstrapMetaResponse:
    """Expose non-secret application metadata and environmental standard identifiers."""
    return BootstrapMetaResponse(
        app=settings.app_name,
        tagline="Breathe Better. Live Brighter.",
        phase="Phase 1 — Foundation & UI Shell",
        aqi_standard="US EPA 40 CFR Part 58 Appendix G",
        emission_standard="DEFRA / US EPA Passenger Transport Averages",
        integrations=IntegrationReadiness(
            mongodb_configured=bool(settings.mongodb_uri.strip()),
            openaq_configured=bool(settings.openaq_api_key.strip()),
            openmeteo_available=True,
            gemini_configured=bool(settings.gemini_api_key.strip()),
        ),
        timestamp=datetime.now(timezone.utc),
    )
