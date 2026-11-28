"""Application settings loaded strictly from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application configuration validated via Pydantic v2."""

    model_config = SettingsConfigDict(
        env_file=".env",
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
    gemini_model: str = "gemini-2.5-flash"

    env_cache_ttl_minutes: int = 20
    rate_limit_auth_per_minute: int = 20
    rate_limit_ai_per_minute: int = 20

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        return value.strip().lower() or "development"

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins cleanly without wildcards."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()
