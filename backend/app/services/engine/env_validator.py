"""Environmental data validation, freshness evaluation, and dispersion analysis."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.models.action_plan import (
    DataFreshnessInfo,
    DataQualityStatus,
    SupportingEnvironmentInfo,
)
from app.models.environment import EnvironmentalSnapshotResponse


@dataclass(frozen=True)
class ValidatedEnvironmentContext:
    data_quality: DataQualityStatus
    freshness: DataFreshnessInfo
    supporting_info: SupportingEnvironmentInfo
    aqi_value: Optional[int]
    aqi_tier: int
    aqi_category: str
    dominant_pollutant: Optional[str]
    pm25_ugm3: Optional[float]
    pm10_ugm3: Optional[float]
    temperature_c: Optional[float]
    humidity_pct: Optional[int]
    wind_speed_kmh: Optional[float]
    wind_compass: str
    precipitation_mm: float
    stagnation_risk: bool
    is_rainy: bool
    is_cold_inversion_risk: bool
    best_window_label: Optional[str]


def _pick_pollutant_value(snapshot: EnvironmentalSnapshotResponse, param: str) -> Optional[float]:
    for p in snapshot.pollutants:
        if p.parameter == param and p.is_available and p.value is not None:
            return float(p.value)
    return None


def _compute_best_window(snapshot: EnvironmentalSnapshotResponse) -> Optional[str]:
    """Identify lowest-PM2.5 or highest-wind daytime window from hourly trends/forecast."""
    points = snapshot.trend_24h or []
    valid = [pt for pt in points if pt.pm25 is not None]
    if valid:
        best_pt = min(valid, key=lambda x: x.pm25)  # type: ignore[arg-type]
        return f"around {best_pt.label} (lowest recent PM2.5: {best_pt.pm25} µg/m³)"

    forecast = snapshot.weather.hourly_forecast or []
    windy = [pt for pt in forecast if pt.wind_speed_kmh is not None]
    if windy:
        best_w = max(windy, key=lambda x: x.wind_speed_kmh)  # type: ignore[arg-type]
        return f"around {best_w.timestamp.strftime('%H:%M UTC')} (wind ~{best_w.wind_speed_kmh} km/h)"
    return None


def evaluate_environmental_context(
    snapshot: Optional[EnvironmentalSnapshotResponse],
) -> ValidatedEnvironmentContext:
    """Validate snapshot completeness, freshness, weather flags, and stagnation risk."""
    if snapshot is None:
        freshness = DataFreshnessInfo(
            status="missing",
            label="Environmental telemetry unavailable",
            fetched_at=None,
            freshness_minutes=None,
            is_stale=False,
        )
        supporting = SupportingEnvironmentInfo()
        return ValidatedEnvironmentContext(
            data_quality="missing",
            freshness=freshness,
            supporting_info=supporting,
            aqi_value=None,
            aqi_tier=-1,
            aqi_category="Unavailable",
            dominant_pollutant=None,
            pm25_ugm3=None,
            pm10_ugm3=None,
            temperature_c=None,
            humidity_pct=None,
            wind_speed_kmh=None,
            wind_compass="—",
            precipitation_mm=0.0,
            stagnation_risk=False,
            is_rainy=False,
            is_cold_inversion_risk=False,
            best_window_label=None,
        )

    now = datetime.now(timezone.utc)
    fetched_at = snapshot.diagnostics.fetched_at
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    age_minutes = max(0, int((now - fetched_at).total_seconds() // 60))

    available_pollutants = [p for p in snapshot.pollutants if p.is_available]
    all_stale = bool(available_pollutants) and all(p.is_stale for p in available_pollutants)
    is_stale = bool(snapshot.diagnostics.is_stale or all_stale or age_minutes > 180)

    aqi_val = snapshot.aqi.value
    if aqi_val is None or len(available_pollutants) == 0:
        quality: DataQualityStatus = "missing"
        freshness_label = "No valid pollutant measurements available"
    elif is_stale:
        quality = "stale"
        freshness_label = f"Stale reading ({age_minutes}m old)"
    elif len(available_pollutants) < 4 or not snapshot.weather.is_available:
        quality = "partial"
        freshness_label = f"Partial live feed ({age_minutes}m ago)"
    else:
        quality = "live"
        freshness_label = f"Live telemetry ({age_minutes}m ago)"

    pm25 = _pick_pollutant_value(snapshot, "pm25")
    pm10 = _pick_pollutant_value(snapshot, "pm10")
    temp_c = snapshot.weather.temperature_c
    humidity = snapshot.weather.humidity_pct
    wind_kmh = snapshot.weather.wind_speed_kmh
    precip = float(snapshot.weather.precipitation_mm or 0.0)

    stagnation_risk = bool(
        (wind_kmh is not None and wind_kmh < 8.0)
        and (snapshot.aqi.tier >= 2 or (pm25 is not None and pm25 >= 35.5))
    )
    is_rainy = precip >= 0.5
    is_cold_inversion_risk = bool(temp_c is not None and temp_c <= 16.0 and stagnation_risk)

    source_summary = ", ".join(snapshot.diagnostics.attributions[:2]) or "Environmental telemetry"
    freshness = DataFreshnessInfo(
        status=quality,
        label=freshness_label,
        fetched_at=fetched_at,
        freshness_minutes=age_minutes,
        is_stale=is_stale,
    )
    supporting = SupportingEnvironmentInfo(
        aqi_value=aqi_val,
        aqi_category=snapshot.aqi.category,
        aqi_tier=snapshot.aqi.tier,
        dominant_pollutant=snapshot.aqi.dominant_pollutant,
        pm25_ugm3=pm25,
        pm10_ugm3=pm10,
        temperature_c=temp_c,
        humidity_pct=humidity,
        wind_speed_kmh=wind_kmh,
        wind_compass=snapshot.weather.wind_compass or "—",
        precipitation_mm=precip,
        source=source_summary,
    )

    return ValidatedEnvironmentContext(
        data_quality=quality,
        freshness=freshness,
        supporting_info=supporting,
        aqi_value=aqi_val,
        aqi_tier=snapshot.aqi.tier,
        aqi_category=snapshot.aqi.category,
        dominant_pollutant=snapshot.aqi.dominant_pollutant,
        pm25_ugm3=pm25,
        pm10_ugm3=pm10,
        temperature_c=temp_c,
        humidity_pct=humidity,
        wind_speed_kmh=wind_kmh,
        wind_compass=snapshot.weather.wind_compass or "—",
        precipitation_mm=precip,
        stagnation_risk=stagnation_risk,
        is_rainy=is_rainy,
        is_cold_inversion_risk=is_cold_inversion_risk,
        best_window_label=_compute_best_window(snapshot),
    )
