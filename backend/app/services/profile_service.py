"""User profile, family profile, onboarding, and preference persistence services."""

from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import status
from pymongo.database import Database

from app.core.exceptions import AervanaException
from app.models.auth import LocationInfo, UserPublic
from app.models.profile import (
    CurrentSessionBundleResponse,
    DailyCommuteInfo,
    FamilyProfileInput,
    FamilyProfileResponse,
    IndoorPurifierInfo,
    PreferencesInput,
    PreferencesResponse,
    UserProfileUpdate,
)


def _assert_same_user(requester_user_id: str, target_user_id: Optional[str]) -> str:
    """Strictly isolate user data by rejecting cross-user access attempts."""
    if target_user_id is not None and target_user_id != requester_user_id:
        raise AervanaException(
            code="FORBIDDEN_RESOURCE_ACCESS",
            message="You do not have permission to access another user's profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return requester_user_id


def _serialize_user_doc(doc: dict) -> UserPublic:
    return UserPublic(
        id=str(doc["_id"]) if "_id" in doc else str(doc["id"]),
        email=doc["email"],
        full_name=doc["full_name"],
        active_location=LocationInfo(**doc.get("active_location", {})),
        onboarding_completed=bool(doc.get("onboarding_completed", False)),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
        last_login_at=doc.get("last_login_at"),
    )


def _serialize_family_doc(doc: dict) -> FamilyProfileResponse:
    return FamilyProfileResponse(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        location=LocationInfo(**doc.get("location", {})),
        family_size=doc["family_size"],
        age_groups=doc.get("age_groups", []),
        home_type=doc.get("home_type", "apartment"),
        work_study_routine=doc.get("work_study_routine", "hybrid"),
        daily_commute=DailyCommuteInfo(**doc.get("daily_commute", {})),
        transportation_preference=doc.get("transportation_preference", "metro_transit"),
        outdoor_activity_habits=doc.get("outdoor_activity_habits", []),
        indoor_air_purifier=IndoorPurifierInfo(**doc.get("indoor_air_purifier", {})),
        sustainability_preferences=doc.get("sustainability_preferences", []),
        updated_at=doc["updated_at"],
    )


def _serialize_preferences_doc(doc: dict) -> PreferencesResponse:
    return PreferencesResponse(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        temperature_unit=doc.get("temperature_unit", "celsius"),
        aqi_standard=doc.get("aqi_standard", "US_EPA"),
        aqi_alert_threshold=doc.get("aqi_alert_threshold", 101),
        notifications_enabled=bool(doc.get("notifications_enabled", True)),
        daily_summary_opt_in=bool(doc.get("daily_summary_opt_in", False)),
        privacy_minimal_mode=bool(doc.get("privacy_minimal_mode", True)),
        updated_at=doc["updated_at"],
    )


def ensure_starter_family_and_preferences(
    db: Database,
    user_id: str,
    default_location: LocationInfo,
    now: Optional[datetime] = None,
) -> tuple[dict, dict]:
    """Create initial family_profiles and preferences records if absent."""
    timestamp = now or datetime.now(timezone.utc)

    family_doc = db["family_profiles"].find_one({"user_id": user_id})
    if family_doc is None:
        starter_family = FamilyProfileInput(location=default_location, complete_onboarding=False)
        family_payload = starter_family.model_dump(exclude={"complete_onboarding"})
        family_payload.update({"user_id": user_id, "updated_at": timestamp})
        res = db["family_profiles"].insert_one(family_payload)
        family_payload["_id"] = res.inserted_id
        family_doc = family_payload

    pref_doc = db["preferences"].find_one({"user_id": user_id})
    if pref_doc is None:
        starter_pref = PreferencesInput()
        pref_payload = starter_pref.model_dump()
        pref_payload.update({"user_id": user_id, "updated_at": timestamp})
        res = db["preferences"].insert_one(pref_payload)
        pref_payload["_id"] = res.inserted_id
        pref_doc = pref_payload

    return family_doc, pref_doc


def get_session_bundle(db: Database, current_user: dict) -> CurrentSessionBundleResponse:
    """Return full authenticated user, family profile, and preferences bundle."""
    user_id = current_user["id"]
    location = LocationInfo(**current_user.get("active_location", {}))
    family_doc, pref_doc = ensure_starter_family_and_preferences(db, user_id, location)
    return CurrentSessionBundleResponse(
        user=_serialize_user_doc(current_user),
        family_profile=_serialize_family_doc(family_doc),
        preferences=_serialize_preferences_doc(pref_doc),
    )


def update_user_profile(
    db: Database,
    user_id: str,
    payload: UserProfileUpdate,
) -> UserPublic:
    """Update user display name and/or active location."""
    now = datetime.now(timezone.utc)
    updates: dict = {"updated_at": now}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name
    if payload.active_location is not None:
        loc_dict = payload.active_location.model_dump()
        updates["active_location"] = loc_dict
        db["family_profiles"].update_one(
            {"user_id": user_id},
            {"$set": {"location": loc_dict, "updated_at": now}},
        )

    query_id = ObjectId(user_id) if ObjectId.is_valid(user_id) else user_id
    db["users"].update_one({"_id": query_id}, {"$set": updates})
    updated_doc = db["users"].find_one({"_id": query_id})
    if updated_doc is None:
        raise AervanaException(
            code="USER_NOT_FOUND",
            message="User account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    updated_doc.pop("password_hash", None)
    return _serialize_user_doc(updated_doc)


def get_family_profile(
    db: Database,
    requester_user_id: str,
    target_user_id: Optional[str] = None,
) -> FamilyProfileResponse:
    """Fetch family profile strictly scoped to authenticated owner."""
    owner_id = _assert_same_user(requester_user_id, target_user_id)
    doc = db["family_profiles"].find_one({"user_id": owner_id})
    if doc is None:
        doc, _ = ensure_starter_family_and_preferences(db, owner_id, LocationInfo())
    return _serialize_family_doc(doc)


def upsert_family_profile(
    db: Database,
    user_id: str,
    payload: FamilyProfileInput,
) -> FamilyProfileResponse:
    """Persist onboarding and family profile fields strictly under user_id."""
    now = datetime.now(timezone.utc)
    family_data = payload.model_dump(exclude={"complete_onboarding"})
    family_data.update({"user_id": user_id, "updated_at": now})

    existing = db["family_profiles"].find_one({"user_id": user_id})
    if existing is None:
        res = db["family_profiles"].insert_one(family_data)
        family_data["_id"] = res.inserted_id
        saved_doc = family_data
    else:
        db["family_profiles"].update_one({"user_id": user_id}, {"$set": family_data})
        saved_doc = db["family_profiles"].find_one({"user_id": user_id})

    user_updates: dict = {
        "active_location": payload.location.model_dump(),
        "updated_at": now,
    }
    if payload.complete_onboarding:
        user_updates["onboarding_completed"] = True

    query_id = ObjectId(user_id) if ObjectId.is_valid(user_id) else user_id
    db["users"].update_one({"_id": query_id}, {"$set": user_updates})

    return _serialize_family_doc(saved_doc)


def get_preferences(
    db: Database,
    requester_user_id: str,
    target_user_id: Optional[str] = None,
) -> PreferencesResponse:
    """Fetch user preferences strictly scoped to authenticated owner."""
    owner_id = _assert_same_user(requester_user_id, target_user_id)
    doc = db["preferences"].find_one({"user_id": owner_id})
    if doc is None:
        _, doc = ensure_starter_family_and_preferences(db, owner_id, LocationInfo())
    return _serialize_preferences_doc(doc)


def upsert_preferences(
    db: Database,
    user_id: str,
    payload: PreferencesInput,
) -> PreferencesResponse:
    """Persist user preferences strictly under user_id."""
    now = datetime.now(timezone.utc)
    pref_data = payload.model_dump()
    pref_data.update({"user_id": user_id, "updated_at": now})

    existing = db["preferences"].find_one({"user_id": user_id})
    if existing is None:
        res = db["preferences"].insert_one(pref_data)
        pref_data["_id"] = res.inserted_id
        saved_doc = pref_data
    else:
        db["preferences"].update_one({"user_id": user_id}, {"$set": pref_data})
        saved_doc = db["preferences"].find_one({"user_id": user_id})

    return _serialize_preferences_doc(saved_doc)
