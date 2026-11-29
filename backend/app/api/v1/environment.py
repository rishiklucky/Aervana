"""Protected endpoints for live air quality, weather, and OpenAQ station discovery."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.core.security import get_current_user
from app.models.environment import (
    EnvironmentalSnapshotResponse,
    StationDiscoveryResponse,
)
from app.services.environment_service import (
    discover_nearby_stations,
    get_current_environment,
)

router = APIRouter(prefix="/environment", tags=["Environment & Telemetry"])


@router.get(
    "/current",
    response_model=EnvironmentalSnapshotResponse,
    summary="Get live or cached air quality, US EPA AQI, weather, and stations",
)
async def read_current_environment(
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    location_name: Optional[str] = Query(default=None, min_length=2, max_length=120),
    refresh: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> EnvironmentalSnapshotResponse:
    """Return fused air quality, EPA AQI, weather, and station telemetry for active coordinates."""
    active_loc = current_user.get("active_location") or {}
    resolved_lat = lat if lat is not None else float(active_loc.get("lat", 28.5494))
    resolved_lon = lon if lon is not None else float(active_loc.get("lon", 77.2001))
    resolved_name = location_name or active_loc.get("name") or "South Delhi · Hauz Khas"

    return await get_current_environment(
        db=db_manager.get_database(),
        settings=settings,
        lat=resolved_lat,
        lon=resolved_lon,
        location_name=resolved_name,
        force_refresh=refresh,
    )


@router.get(
    "/stations",
    response_model=StationDiscoveryResponse,
    summary="Discover nearby OpenAQ v3 monitoring stations",
)
async def read_nearby_stations(
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    radius_km: int = Query(default=25, ge=1, le=25),
    location_name: Optional[str] = Query(default=None, min_length=2, max_length=120),
    current_user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> StationDiscoveryResponse:
    """Discover OpenAQ v3 stations within the configured radius."""
    active_loc = current_user.get("active_location") or {}
    resolved_lat = lat if lat is not None else float(active_loc.get("lat", 28.5494))
    resolved_lon = lon if lon is not None else float(active_loc.get("lon", 77.2001))
    resolved_name = location_name or active_loc.get("name") or "South Delhi · Hauz Khas"

    return await discover_nearby_stations(
        settings=settings,
        lat=resolved_lat,
        lon=resolved_lon,
        location_name=resolved_name,
        radius_km=radius_km,
    )
