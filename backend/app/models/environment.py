"""Pydantic schemas for live air quality, weather, monitoring stations, and trends."""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


SeverityLevel = Literal["good", "moderate", "sensitive", "unhealthy", "info"]


class LocationSearchItem(BaseModel):
    name: str
    city: str
    zone: str
    country: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    timezone: Optional[str] = None
    source: str = "Open-Meteo Geocoding"


class PollutantReading(BaseModel):
    parameter: Literal["pm25", "pm10", "no2", "so2", "o3", "co"]
    display_name: str
    value: Optional[float] = None
    unit: str
    sub_index_aqi: Optional[int] = None
    category: str
    severity: SeverityLevel
    is_available: bool
    is_stale: bool = False
    measured_at: Optional[datetime] = None
    freshness_minutes: Optional[int] = None
    source: str
    source_type: Literal["station_measured", "regional_model", "unavailable"]
    description: str


class AqiSummary(BaseModel):
    value: Optional[int] = None
    category: str
    severity: SeverityLevel
    tier: int
    guidance: str
    dominant_pollutant: Optional[str] = None
    sub_indices: Dict[str, int] = Field(default_factory=dict)
    standard: str
    is_calculated: bool = True


class WeatherHourlyPoint(BaseModel):
    timestamp: datetime
    temperature_c: Optional[float] = None
    humidity_pct: Optional[int] = None
    wind_speed_kmh: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    precipitation_mm: Optional[float] = None


class WeatherSummary(BaseModel):
    temperature_c: Optional[float] = None
    apparent_temperature_c: Optional[float] = None
    humidity_pct: Optional[int] = None
    wind_speed_kmh: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    wind_compass: str = "—"
    precipitation_mm: Optional[float] = None
    weather_code: Optional[int] = None
    weather_label: str = "Unavailable"
    measured_at: Optional[datetime] = None
    freshness_minutes: Optional[int] = None
    source: str
    is_available: bool = True
    hourly_forecast: List[WeatherHourlyPoint] = Field(default_factory=list)


class StationMeasurementItem(BaseModel):
    parameter: str
    display_name: str
    value: float
    unit: str
    measured_at: Optional[datetime] = None
    freshness_minutes: Optional[int] = None
    is_stale: bool = False


class MonitoringStation(BaseModel):
    station_id: int
    name: str
    locality: Optional[str] = None
    country: Optional[str] = None
    provider: str
    owner: Optional[str] = None
    is_monitor: bool = True
    is_mobile: bool = False
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    distance_km: float
    measurements: List[StationMeasurementItem] = Field(default_factory=list)
    last_updated: Optional[datetime] = None
    source: str = "OpenAQ v3"


class AirQualityTrendPoint(BaseModel):
    timestamp: datetime
    label: str
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    no2: Optional[float] = None
    o3: Optional[float] = None
    calculated_aqi: Optional[int] = None


class SourceDiagnostics(BaseModel):
    openaq_status: Literal[
        "ok",
        "api_key_required",
        "invalid_api_key",
        "no_stations_nearby",
        "rate_limited",
        "upstream_error",
    ]
    openaq_message: str
    openmeteo_aq_status: Literal["ok", "rate_limited", "upstream_error"]
    openmeteo_weather_status: Literal["ok", "rate_limited", "upstream_error"]
    cache_hit: bool = False
    is_stale: bool = False
    fetched_at: datetime
    expires_at: datetime
    attributions: List[str] = Field(default_factory=list)


class EnvironmentalSnapshotResponse(BaseModel):
    location_key: str
    location_name: str
    lat: float
    lon: float
    aqi: AqiSummary
    pollutants: List[PollutantReading]
    weather: WeatherSummary
    stations: List[MonitoringStation]
    trend_24h: List[AirQualityTrendPoint]
    trend_7d: List[AirQualityTrendPoint]
    diagnostics: SourceDiagnostics


class StationDiscoveryResponse(BaseModel):
    location_name: str
    lat: float
    lon: float
    radius_km: int
    openaq_status: str
    openaq_message: str
    stations: List[MonitoringStation]
    fetched_at: datetime


class BreakpointRange(BaseModel):
    bp_low: float
    bp_high: float
    aqi_low: int
    aqi_high: int


class AqiMethodologyResponse(BaseModel):
    standard: str
    formula: str
    unit_notes: List[str]
    breakpoints: Dict[str, List[BreakpointRange]]
