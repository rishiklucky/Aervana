"""Application settings loaded strictly from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_GEMINI_FALLBACK_MODELS: List[str] = [
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

GEMINI_MODEL_ALIASES: dict[str, str] = {
    "gemini 4 hydrogen": "gemini-4-hydrogen",
    "gemini-4-hydrogen": "gemini-4-hydrogen",
    "gemini 3.8 flash": "gemini-3.8-flash",
    "gemini-3.8-flash": "gemini-3.8-flash",
    "gemini 3.6 flash": "gemini-3.6-flash",
    "gemini-3.6-flash": "gemini-3.6-flash",
    "gemini 3.5 flash lite": "gemini-3.5-flash-lite",
    "gemini 3.5 flash-lite": "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini 3.1 flash lite": "gemini-3.1-flash-lite",
    "gemini 3.1 flash-lite": "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite": "gemini-3.1-flash-lite",
    "gemini 3 flash": "gemini-3-flash-preview",
    "gemini-3-flash": "gemini-3-flash-preview",
    "gemini-3-flash-preview": "gemini-3-flash-preview",
    "gemini 2.5 flash": "gemini-2.5-flash",
    "gemini-2.5-flash": "gemini-2.5-flash",
    "gemini 2.5 flash lite": "gemini-2.5-flash-lite",
    "gemini 2.5 flash-lite": "gemini-2.5-flash-lite",
    "gemini-2.5-flash-lite": "gemini-2.5-flash-lite",
}


def normalize_gemini_model_name(name: str) -> str:
    """Resolve display names or IDs cleanly to canonical Google Gemini API model codes."""
    cleaned = name.strip()
    if not cleaned:
        return ""
    return GEMINI_MODEL_ALIASES.get(cleaned.lower(), cleaned)


class Settings(BaseSettings):
    """Typed application configuration validated via Pydantic v2."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Aervana"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    mongodb_uri: str = ""
    mongodb_db_name: str = "aervana"

    jwt_secret_key: str = Field(default="dev-only-change-in-production-use-32-bytes")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    openaq_api_key: str = ""
    openaq_base_url: str = "https://api.openaq.org/v3"
    openmeteo_air_quality_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
    openmeteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    openmeteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"

    @field_validator("openmeteo_air_quality_url")
    @classmethod
    def ensure_air_quality_host(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned.startswith("https://api.open-meteo.com/v1/air-quality"):
            return cleaned.replace(
                "https://api.open-meteo.com/v1/air-quality",
                "https://air-quality-api.open-meteo.com/v1/air-quality",
            )
        return cleaned

    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"
    gemini_fallback_models: str = ",".join(DEFAULT_GEMINI_FALLBACK_MODELS)

    env_cache_ttl_minutes: int = 20
    rate_limit_auth_per_minute: int = 20
    rate_limit_ai_per_minute: int = 20

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        return value.strip().lower() or "development"

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        alg = value.strip().upper()
        if alg not in {"HS256", "HS384", "HS512"}:
            raise ValueError("Unsupported JWT algorithm; must be HS256, HS384, or HS512.")
        return alg

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment == "production":
            secret = (self.jwt_secret_key or "").strip()
            insecure_defaults = {
                "dev-only-change-in-production-use-32-bytes",
                "replace-with-a-strong-32-byte-random-secret",
                "changeme",
            }
            if len(secret) < 32 or secret in insecure_defaults:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong >= 32-character secret in production."
                )
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins cleanly without wildcards."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip() and origin.strip() != "*"
        ]

    @property
    def gemini_model_chain(self) -> List[str]:
        """Return ordered, deduplicated Gemini primary + fallback API model IDs."""
        candidates: List[str] = []
        primary = normalize_gemini_model_name(self.gemini_model)
        if primary:
            candidates.append(primary)
        for raw in self.gemini_fallback_models.split(","):
            model_id = normalize_gemini_model_name(raw)
            if model_id and model_id not in candidates:
                candidates.append(model_id)
        if not candidates:
            return list(DEFAULT_GEMINI_FALLBACK_MODELS)
        return candidates


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()
