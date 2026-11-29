"""Location search endpoint backed by Open-Meteo Geocoding."""

from typing import List

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_location_search_rate_limit
from app.core.security import get_current_user
from app.models.environment import LocationSearchItem
from app.services.environment_service import search_locations

router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get(
    "/search",
    response_model=List[LocationSearchItem],
    dependencies=[Depends(enforce_location_search_rate_limit)],
    summary="Search cities or neighborhoods to resolve coordinates",
)
async def search_location_candidates(
    q: str = Query(..., min_length=2, max_length=80),
    _current_user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> List[LocationSearchItem]:
    """Return normalized city and neighborhood search results with fallback geocoding."""
    items = await search_locations(q, settings)
    return [LocationSearchItem(**item) for item in items]
