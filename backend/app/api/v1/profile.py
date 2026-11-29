"""Protected user profile, family profile, onboarding, and preference routes."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.database import get_db
from app.core.rate_limit import enforce_write_rate_limit
from app.core.security import get_current_user
from app.models.auth import UserPublic
from app.models.profile import (
    FamilyProfileInput,
    FamilyProfileResponse,
    PreferencesInput,
    PreferencesResponse,
    UserProfileUpdate,
)
from app.services.auth_service import serialize_user
from app.services.profile_service import (
    get_family_profile,
    get_preferences,
    update_user_profile,
    upsert_family_profile,
    upsert_preferences,
)

router = APIRouter(prefix="/profile", tags=["Profile & Family"])


@router.get("/me", response_model=UserPublic, summary="Get authenticated user's account profile")
async def get_my_profile(current_user: dict = Depends(get_current_user)) -> UserPublic:
    """Return public account details for the authenticated user."""
    return serialize_user(current_user)


@router.patch(
    "/me",
    response_model=UserPublic,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Update account name or active location",
)
async def patch_my_profile(
    payload: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserPublic:
    """Update account profile name or active monitoring coordinates."""
    return update_user_profile(db, current_user["id"], payload)


@router.get(
    "/family",
    response_model=FamilyProfileResponse,
    summary="Get authenticated user's family and lifestyle profile",
)
async def read_my_family_profile(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> FamilyProfileResponse:
    """Return family composition, purifier, and commute details for the current user."""
    return get_family_profile(db, current_user["id"])


@router.get(
    "/family/{target_user_id}",
    response_model=FamilyProfileResponse,
    summary="Read user-scoped family profile (rejects cross-user access)",
)
async def read_scoped_family_profile(
    target_user_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> FamilyProfileResponse:
    """Return family profile after strictly enforcing resource ownership."""
    return get_family_profile(db, current_user["id"], target_user_id=target_user_id)


@router.put(
    "/family",
    response_model=FamilyProfileResponse,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Save onboarding or family profile details",
)
async def save_my_family_profile(
    payload: FamilyProfileInput,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> FamilyProfileResponse:
    """Create or update onboarding and family sensitivity profile."""
    return upsert_family_profile(db, current_user["id"], payload)


@router.get(
    "/preferences",
    response_model=PreferencesResponse,
    summary="Get authenticated user's preferences",
)
async def read_my_preferences(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> PreferencesResponse:
    """Return saved alert threshold and unit preferences."""
    return get_preferences(db, current_user["id"])


@router.get(
    "/preferences/{target_user_id}",
    response_model=PreferencesResponse,
    summary="Read user-scoped preferences (rejects cross-user access)",
)
async def read_scoped_preferences(
    target_user_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> PreferencesResponse:
    """Return scoped user preferences while blocking cross-user reads."""
    return get_preferences(db, current_user["id"], target_user_id=target_user_id)


@router.put(
    "/preferences",
    response_model=PreferencesResponse,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Update authenticated user's preferences",
)
async def save_my_preferences(
    payload: PreferencesInput,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> PreferencesResponse:
    """Persist alert thresholds and notification preferences."""
    return upsert_preferences(db, current_user["id"], payload)
