"""Authentication service: registration, credential verification, and logout revocation."""

from datetime import datetime, timezone

from bson import ObjectId
from fastapi import status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.core.security import (
    create_access_token,
    dummy_verify_password,
    hash_password,
    verify_password,
)
from app.models.auth import AuthResponse, LocationInfo, LoginRequest, RegisterRequest, UserPublic
from app.services.profile_service import ensure_starter_family_and_preferences


def serialize_user(doc: dict) -> UserPublic:
    """Serialize a MongoDB user document into a safe public schema without secrets."""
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


def register_user(db: Database, payload: RegisterRequest, settings: Settings) -> AuthResponse:
    """Register a new user with Argon2id hashing and starter family/preferences records."""
    normalized_email = payload.email.strip().lower()
    now = datetime.now(timezone.utc)
    default_location = LocationInfo(
        name=payload.location_name.strip() if payload.location_name else "South Delhi · Hauz Khas"
    )

    user_doc = {
        "email": normalized_email,
        "full_name": payload.full_name,
        "password_hash": hash_password(payload.password),
        "active_location": default_location.model_dump(),
        "onboarding_completed": False,
        "created_at": now,
        "updated_at": now,
        "last_login_at": now,
    }

    try:
        insert_res = db["users"].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise AervanaException(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists. Try signing in instead.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    user_id = str(insert_res.inserted_id)
    user_doc["_id"] = insert_res.inserted_id

    ensure_starter_family_and_preferences(db, user_id, default_location, now)

    token, _, expires_in = create_access_token(user_id, settings)
    return AuthResponse(
        access_token=token,
        expires_in=expires_in,
        user=serialize_user(user_doc),
    )


def authenticate_user(db: Database, payload: LoginRequest, settings: Settings) -> AuthResponse:
    """Verify credentials with constant-work timing and issue a signed JWT access token."""
    normalized_email = payload.email.strip().lower()
    user_doc = db["users"].find_one({"email": normalized_email})
    if user_doc is None:
        dummy_verify_password(payload.password)
        raise AervanaException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise AervanaException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    now = datetime.now(timezone.utc)
    db["users"].update_one(
        {"_id": user_doc["_id"]},
        {"$set": {"last_login_at": now, "updated_at": now}},
    )
    user_doc["last_login_at"] = now
    user_doc["updated_at"] = now

    user_id = str(user_doc["_id"])
    token, _, expires_in = create_access_token(user_id, settings)
    return AuthResponse(
        access_token=token,
        expires_in=expires_in,
        user=serialize_user(user_doc),
    )


def revoke_session_token(db: Database, token_payload: dict) -> None:
    """Persist token JTI idempotently until expiration so logged-out tokens cannot be reused."""
    exp_ts = int(token_payload.get("exp", 0))
    expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc)
    db["revoked_tokens"].update_one(
        {"jti": token_payload["jti"]},
        {
            "$set": {
                "jti": token_payload["jti"],
                "user_id": token_payload["sub"],
                "expires_at": expires_at,
                "revoked_at": datetime.now(timezone.utc),
            }
        },
        upsert=True,
    )


def get_user_by_id(db: Database, user_id: str) -> dict:
    """Fetch a sanitized user document by ID without loading password_hash."""
    query_id = ObjectId(user_id) if ObjectId.is_valid(user_id) else user_id
    doc = db["users"].find_one({"_id": query_id}, {"password_hash": 0})
    if doc is None:
        raise AervanaException(
            code="USER_NOT_FOUND",
            message="User account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return doc
