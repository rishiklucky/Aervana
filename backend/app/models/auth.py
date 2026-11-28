"""Pydantic schemas for user registration, login, and JWT session responses."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class LocationInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="South Delhi · Hauz Khas", min_length=2, max_length=120)
    city: str = Field(default="New Delhi", min_length=1, max_length=80)
    zone: str = Field(default="Hauz Khas", min_length=1, max_length=80)
    country: str = Field(default="India", min_length=1, max_length=80)
    lat: float = Field(default=28.5494, ge=-90.0, le=90.0)
    lon: float = Field(default=77.2001, ge=-180.0, le=180.0)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    location_name: Optional[str] = Field(default=None, min_length=2, max_length=120)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        has_letter = any(ch.isalpha() for ch in value)
        has_digit = any(ch.isdigit() for ch in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must include at least one letter and one number.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    active_location: LocationInfo
    onboarding_completed: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserPublic


class LogoutResponse(BaseModel):
    message: str
