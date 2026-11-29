"""Protected API routes for community challenges, personal goals, logs & analytics."""

from typing import List

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.core.database import get_db
from app.core.rate_limit import enforce_write_rate_limit
from app.core.security import get_current_user
from app.models.community import (
    ChallengeItemResponse,
    ChallengeProgressUpdateRequest,
    CommunityAnalyticsOverviewResponse,
    SustainabilityLogCreateRequest,
    SustainabilityLogItem,
    UserGoalCreateRequest,
    UserGoalItem,
    UserGoalProgressRequest,
)
from app.services.community_service import (
    build_community_analytics_overview,
    create_sustainability_log,
    create_user_goal,
    delete_user_goal,
    join_challenge,
    leave_challenge,
    list_challenges_for_user,
    list_user_goals,
    record_challenge_progress,
    update_user_goal_progress,
)

router = APIRouter(prefix="/community", tags=["Community & Analytics"])


@router.get(
    "/overview",
    response_model=CommunityAnalyticsOverviewResponse,
    summary="Get complete challenges, goals, achievements, logs & weekly/monthly analytics",
)
async def read_community_overview(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> CommunityAnalyticsOverviewResponse:
    """Return real database-backed challenges, goals, achievements, logs, and analytics."""
    return build_community_analytics_overview(db=db, user_id=str(current_user["id"]))


@router.get(
    "/challenges",
    response_model=List[ChallengeItemResponse],
    summary="List sustainability challenges with real cohort counts and user progress",
)
async def read_challenges(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[ChallengeItemResponse]:
    """List seeded sustainability challenges with real cohort counts."""
    return list_challenges_for_user(db=db, user_id=str(current_user["id"]))


@router.post(
    "/challenges/{challenge_id}/join",
    response_model=ChallengeItemResponse,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Join a community challenge",
)
async def post_join_challenge(
    challenge_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ChallengeItemResponse:
    """Enroll the authenticated user in a community challenge."""
    return join_challenge(db=db, user_id=str(current_user["id"]), challenge_id=challenge_id)


@router.post(
    "/challenges/{challenge_id}/leave",
    response_model=ChallengeItemResponse,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Leave a joined community challenge",
)
async def post_leave_challenge(
    challenge_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ChallengeItemResponse:
    """Withdraw the authenticated user from a joined community challenge."""
    return leave_challenge(db=db, user_id=str(current_user["id"]), challenge_id=challenge_id)


@router.post(
    "/challenges/{challenge_id}/progress",
    response_model=ChallengeItemResponse,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Increment progress on a challenge and record activity history",
)
async def post_challenge_progress(
    challenge_id: str,
    payload: ChallengeProgressUpdateRequest = ChallengeProgressUpdateRequest(),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ChallengeItemResponse:
    """Record incremental progress on a joined community challenge."""
    return record_challenge_progress(
        db=db,
        user_id=str(current_user["id"]),
        challenge_id=challenge_id,
        increment=payload.increment,
        note=payload.note,
    )


@router.post(
    "/logs",
    response_model=SustainabilityLogItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Log a sustainable lifestyle activity",
)
async def post_sustainability_log(
    payload: SustainabilityLogCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> SustainabilityLogItem:
    """Persist a verified eco-activity log entry for CO2e tracking."""
    return create_sustainability_log(db=db, user_id=str(current_user["id"]), payload=payload)


@router.get(
    "/goals",
    response_model=List[UserGoalItem],
    summary="List user's personal sustainability goals",
)
async def read_goals(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[UserGoalItem]:
    """List personal sustainability goals owned by the current user."""
    return list_user_goals(db=db, user_id=str(current_user["id"]))


@router.post(
    "/goals",
    response_model=UserGoalItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Create a personal sustainability goal",
)
async def post_goal(
    payload: UserGoalCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserGoalItem:
    """Create a custom sustainability goal target for the user."""
    return create_user_goal(db=db, user_id=str(current_user["id"]), payload=payload)


@router.patch(
    "/goals/{goal_id}",
    response_model=UserGoalItem,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Update progress on a personal sustainability goal",
)
async def patch_goal(
    goal_id: str,
    payload: UserGoalProgressRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserGoalItem:
    """Increment or update progress on an owned sustainability goal."""
    return update_user_goal_progress(
        db=db,
        user_id=str(current_user["id"]),
        goal_id=goal_id,
        payload=payload,
    )


@router.delete(
    "/goals/{goal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Delete a personal sustainability goal",
)
async def remove_goal(
    goal_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> None:
    """Remove an owned personal sustainability goal."""
    delete_user_goal(db=db, user_id=str(current_user["id"]), goal_id=goal_id)
