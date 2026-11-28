"""Shared response schemas for health, bootstrap metadata, and error envelopes."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class DatabaseStatus(BaseModel):
    configured: bool
    status: Literal["connected", "not_configured", "disconnected", "unavailable"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    version: str
    environment: str
    database: DatabaseStatus
    timestamp: datetime


class IntegrationReadiness(BaseModel):
    mongodb_configured: bool
    openaq_configured: bool
    openmeteo_available: bool
    gemini_configured: bool


class BootstrapMetaResponse(BaseModel):
    app: str
    tagline: str
    phase: str
    aqi_standard: str
    emission_standard: str
    integrations: IntegrationReadiness
    timestamp: datetime
