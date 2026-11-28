"""Password hashing (Argon2id), JWT management, and auth FastAPI dependencies."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from bson import ObjectId
from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pymongo.database import Database

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AervanaException

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)
_DUMMY_PASSWORD_HASH = _password_hasher.hash("aervana-constant-time-dummy-secret-check")

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext password against stored Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def dummy_verify_password(plain_password: str) -> None:
    """Perform constant-work Argon2id verification when account email does not exist."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def create_access_token(
    user_id: str,
    settings: Settings,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, str, int]:
    """Create a signed HS256 JWT access token with explicit exp and jti."""
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    exp = now + delta
    jti = uuid.uuid4().hex
    payload = {
        "sub": user_id,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, int(delta.total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate JWT signature and expiration."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise AervanaException(
            code="INVALID_OR_EXPIRED_TOKEN",
            message="Your session is invalid or has expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if not payload.get("sub") or not payload.get("jti"):
        raise AervanaException(
            code="INVALID_TOKEN_PAYLOAD",
            message="Authentication token is missing required claims.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload


def _parse_object_id(raw_id: str) -> ObjectId | str:
    if ObjectId.is_valid(raw_id):
        return ObjectId(raw_id)
    return raw_id


def get_current_token_payload(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """Validate Bearer JWT and reject tokens revoked on logout."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AervanaException(
            code="AUTHENTICATION_REQUIRED",
            message="Authentication credentials are required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(credentials.credentials, settings)
    revoked = db["revoked_tokens"].find_one({"jti": payload["jti"]}, {"_id": 1})
    if revoked is not None:
        raise AervanaException(
            code="SESSION_REVOKED",
            message="This session has been signed out. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload


def get_current_user(
    payload: dict[str, Any] = Depends(get_current_token_payload),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """Resolve authenticated user document while stripping password_hash."""
    user_id = payload["sub"]
    doc = db["users"].find_one({"_id": _parse_object_id(user_id)}, {"password_hash": 0})
    if doc is None:
        raise AervanaException(
            code="USER_NOT_FOUND",
            message="Account no longer exists. Please register or sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    doc["id"] = str(doc.pop("_id"))
    return doc
