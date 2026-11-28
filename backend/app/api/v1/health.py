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
from app.models.environment import AqiMethodologyResponse, BreakpointRange
from app.services.engine.aqi_calculator import EPA_BREAKPOINTS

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
        phase="Phase 3 — Live Air Quality & Weather Integration",
        aqi_standard="US EPA 40 CFR Part 58 Appendix G (2024 PM2.5)",
        emission_standard="DEFRA / US EPA Passenger Transport Averages",
        integrations=IntegrationReadiness(
            mongodb_configured=bool(settings.mongodb_uri.strip()),
            openaq_configured=bool(settings.openaq_api_key.strip()),
            openmeteo_available=True,
            gemini_configured=bool(settings.gemini_api_key.strip()),
        ),
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/meta/aqi-methodology",
    response_model=AqiMethodologyResponse,
    summary="Documented US EPA AQI breakpoints and unit validation rules",
)
async def aqi_methodology() -> AqiMethodologyResponse:
    """Expose recognized US EPA AQI breakpoints used by the calculation engine."""
    breakpoints = {
        pollutant: [
            BreakpointRange(bp_low=lo, bp_high=hi, aqi_low=ilo, aqi_high=ihi)
            for lo, hi, ilo, ihi in ranges
        ]
        for pollutant, ranges in EPA_BREAKPOINTS.items()
    }
    return AqiMethodologyResponse(
        standard="US EPA AQI (40 CFR Part 58 Appendix G, 2024 revised PM2.5 breakpoints)",
        formula="Ip = ((I_Hi - I_Lo) / (BP_Hi - BP_Lo)) * (Cp - BP_Lo) + I_Lo",
        unit_notes=[
            "PM2.5 and PM10 breakpoints operate in µg/m³.",
            "O3, NO2, and SO2 convert between µg/m³ and ppb at 25°C, 1 atm (101.325 kPa).",
            "CO converts between µg/m³, mg/m³, and ppm (1 ppm = 1.145 mg/m³).",
            "Missing, negative, NaN, or unsupported unit readings are excluded rather than fabricated.",
        ],
        breakpoints=breakpoints,
    )
