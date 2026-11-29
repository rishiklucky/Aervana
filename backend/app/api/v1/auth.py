"""Authentication endpoints: register, login, logout, and session hydration."""

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import get_current_token_payload, get_current_user
from app.models.auth import AuthResponse, LoginRequest, LogoutResponse, RegisterRequest
from app.models.profile import CurrentSessionBundleResponse
from app.services.auth_service import authenticate_user, register_user, revoke_session_token
from app.services.profile_service import get_session_bundle

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Register a new user account",
)
async def register(
    payload: RegisterRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Register a new user account with hashed credentials and return JWT."""
    return register_user(db, payload, settings)


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Sign in with email and password",
)
async def login(
    payload: LoginRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Authenticate credentials using constant-work Argon2id verification."""
    return authenticate_user(db, payload, settings)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Sign out and revoke current session token",
)
async def logout(
    token_payload: dict = Depends(get_current_token_payload),
    db: Database = Depends(get_db),
) -> LogoutResponse:
    """Revoke the active JWT token identifier until expiration."""
    revoke_session_token(db, token_payload)
    return LogoutResponse(message="Signed out successfully.")


@router.get(
    "/me",
    response_model=CurrentSessionBundleResponse,
    summary="Get authenticated user, family profile, and preferences",
)
async def read_current_session(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> CurrentSessionBundleResponse:
    """Return user profile, family context, and saved preferences."""
    return get_session_bundle(db, current_user)
