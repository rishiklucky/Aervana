"""Protected REST endpoints for context-aware daily action plans and recommendation persistence."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_ai_rate_limit
from app.core.security import get_current_user
from app.models.action_plan import (
    ActionExplanationResponse,
    ActionPlanHistoryItem,
    ActionPlanResponse,
    ActionStatusUpdateRequest,
)
from app.services.action_plan_service import (
    generate_action_explanation,
    get_or_create_today_plan,
    list_action_plan_history,
    update_action_status,
)

router = APIRouter(prefix="/action-plan", tags=["Decision Engine & My Plan"])


@router.get(
    "/today",
    response_model=ActionPlanResponse,
    summary="Get or generate today's context-aware personalized action plan",
)
async def read_today_action_plan(
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    location_name: Optional[str] = Query(default=None, min_length=2, max_length=120),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ActionPlanResponse:
    """Return or generate today's personalized action plan."""
    return await get_or_create_today_plan(
        db=db,
        settings=settings,
        current_user=current_user,
        force_refresh=False,
        lat=lat,
        lon=lon,
        location_name=location_name,
    )


@router.post(
    "/refresh",
    response_model=ActionPlanResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Re-run decision engine with fresh environmental readings and profile updates",
)
async def refresh_today_action_plan(
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    location_name: Optional[str] = Query(default=None, min_length=2, max_length=120),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ActionPlanResponse:
    """Force-refresh environmental data and regenerate today's recommendations."""
    return await get_or_create_today_plan(
        db=db,
        settings=settings,
        current_user=current_user,
        force_refresh=True,
        lat=lat,
        lon=lon,
        location_name=location_name,
    )


@router.patch(
    "/{plan_id}/actions/{action_id}",
    response_model=ActionPlanResponse,
    summary="Update completion status (completed/skipped/pending) of a plan action",
)
async def patch_action_status(
    plan_id: str,
    action_id: str,
    payload: ActionStatusUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ActionPlanResponse:
    """Persist action completion status update on an owned daily plan."""
    return update_action_status(
        db=db,
        user_id=str(current_user["id"]),
        plan_id=plan_id,
        action_id=action_id,
        new_status=payload.status,
    )


@router.post(
    "/{plan_id}/actions/{action_id}/explain",
    response_model=ActionExplanationResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate personalized reasoning and practical alternatives for one action",
)
async def explain_plan_action(
    plan_id: str,
    action_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ActionExplanationResponse:
    """Return personalized reasoning and alternatives for one action item."""
    return await generate_action_explanation(
        db=db,
        settings=settings,
        current_user=current_user,
        plan_id=plan_id,
        action_id=action_id,
    )


@router.get(
    "/history",
    response_model=List[ActionPlanHistoryItem],
    summary="List recent persisted daily action plans and completion history",
)
async def read_action_plan_history(
    limit: int = Query(default=14, ge=1, le=30),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[ActionPlanHistoryItem]:
    """List past daily action plan completion summaries for the authenticated user."""
    return list_action_plan_history(
        db=db,
        user_id=str(current_user["id"]),
        limit=limit,
    )
