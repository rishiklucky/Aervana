"""Snapshot freshness, trend building, partial outage salvage, and MongoDB retention helpers."""

import logging
import math
from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Dict, List, Optional, Tuple

from pymongo.database import Database

from app.core.config import Settings
from app.models.environment import (
    AirQualityTrendPoint,
    EnvironmentalSnapshotResponse,
    MonitoringStation,
    PollutantReading,
)
from app.services.engine.aqi_calculator import compute_sub_index
from app.services.external.openmeteo_client import parse_openmeteo_utc
from app.utils.geo import haversine_km

logger = logging.getLogger(__name__)

ENV_L1_TTL_SECONDS = 120.0
ENV_DEGRADED_L1_TTL_SECONDS = 15.0
ENV_DEGRADED_TTL_SECONDS = 60


def recompute_freshness_minutes(measured_at: object, now: datetime) -> Optional[int]:
    """Return elapsed minutes since a timestamp string or datetime, or None if unavailable."""
    if measured_at is None:
        return None
    dt: Optional[datetime] = None
    if isinstance(measured_at, datetime):
        dt = measured_at
    elif isinstance(measured_at, str):
        dt = parse_openmeteo_utc(measured_at)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return max(0, int((now - dt).total_seconds() // 60))


def is_snapshot_degraded(payload: dict) -> bool:
    """Detect whether a cached snapshot lacks live weather/trends or relies on stale fallback."""
    diagnostics = payload.get("diagnostics") or {}
    weather = payload.get("weather") or {}
    return bool(
        diagnostics.get("is_stale")
        or diagnostics.get("openaq_status") in ("upstream_error", "rate_limited")
        or not weather.get("is_available")
        or not payload.get("trend_24h")
        or not payload.get("trend_7d")
    )


def is_cached_snapshot_reusable(cached_doc: dict, now: datetime) -> bool:
    """Verify TTL and force quick retry on degraded or pre-fix empty-weather cache records."""
    expires_at = cached_doc.get("expires_at")
    if isinstance(expires_at, datetime) and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if not (isinstance(expires_at, datetime) and expires_at > now):
        return False

    payload = cached_doc.get("payload") or {}
    if not is_snapshot_degraded(payload):
        return True

    fetched_at = cached_doc.get("fetched_at")
    if isinstance(fetched_at, datetime):
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        return (now - fetched_at) < timedelta(seconds=ENV_DEGRADED_TTL_SECONDS)
    return False


def build_trends(raw_openmeteo_aq: Optional[dict]) -> Tuple[List[AirQualityTrendPoint], List[AirQualityTrendPoint]]:
    """Build 24-hour and 7-day trend curves from Open-Meteo hourly telemetry."""
    if not raw_openmeteo_aq or not raw_openmeteo_aq.get("hourly"):
        return [], []

    hourly = raw_openmeteo_aq["hourly"]
    times = hourly.get("time") or []
    pm25_arr = hourly.get("pm2_5") or []
    pm10_arr = hourly.get("pm10") or []
    no2_arr = hourly.get("nitrogen_dioxide") or []
    o3_arr = hourly.get("ozone") or []

    cur_time = parse_openmeteo_utc((raw_openmeteo_aq.get("current") or {}).get("time"))
    ref_now = cur_time or datetime.now(timezone.utc)
    cutoff_24h = ref_now - timedelta(hours=24)

    points_24h: List[AirQualityTrendPoint] = []
    daily_buckets: Dict[str, List[Tuple[Optional[float], Optional[float], Optional[int]]]] = {}

    for idx, t_str in enumerate(times):
        ts = parse_openmeteo_utc(t_str)
        if ts is None or ts > ref_now + timedelta(hours=2):
            continue

        p25 = pm25_arr[idx] if idx < len(pm25_arr) else None
        p10 = pm10_arr[idx] if idx < len(pm10_arr) else None
        n2 = no2_arr[idx] if idx < len(no2_arr) else None
        o3v = o3_arr[idx] if idx < len(o3_arr) else None
        sub_aqi = compute_sub_index("pm25", p25, "µg/m³")

        if ts >= cutoff_24h and ts <= ref_now:
            points_24h.append(
                AirQualityTrendPoint(
                    timestamp=ts,
                    label=ts.strftime("%H:%M UTC"),
                    pm25=round(float(p25), 1) if p25 is not None else None,
                    pm10=round(float(p10), 1) if p10 is not None else None,
                    no2=round(float(n2), 1) if n2 is not None else None,
                    o3=round(float(o3v), 1) if o3v is not None else None,
                    calculated_aqi=sub_aqi,
                )
            )

        day_key = ts.strftime("%Y-%m-%d")
        daily_buckets.setdefault(day_key, []).append((p25, p10, sub_aqi))

    points_7d: List[AirQualityTrendPoint] = []
    for day_key in sorted(daily_buckets.keys())[-7:]:
        entries = daily_buckets[day_key]
        valid_p25 = [float(x[0]) for x in entries if x[0] is not None]
        valid_p10 = [float(x[1]) for x in entries if x[1] is not None]
        valid_aqi = [int(x[2]) for x in entries if x[2] is not None]
        day_dt = datetime.strptime(day_key, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        points_7d.append(
            AirQualityTrendPoint(
                timestamp=day_dt,
                label=day_dt.strftime("%a"),
                pm25=round(sum(valid_p25) / len(valid_p25), 1) if valid_p25 else None,
                pm10=round(sum(valid_p10) / len(valid_p10), 1) if valid_p10 else None,
                calculated_aqi=round(sum(valid_aqi) / len(valid_aqi)) if valid_aqi else None,
            )
        )

    return points_24h, points_7d


def build_trends_from_openaq_hours(rows: List[dict]) -> Tuple[List[AirQualityTrendPoint], List[AirQualityTrendPoint]]:
    """Build 24h and 7d PM2.5 + AQI trend points from OpenAQ v3 sensor hourly averages."""
    if not rows:
        return [], []

    now = datetime.now(timezone.utc)
    cutoff_24h = now - timedelta(hours=24)
    hourly_items: List[Tuple[datetime, float, Optional[int]]] = []
    daily_buckets: Dict[str, List[Tuple[float, Optional[int]]]] = {}

    for row in rows:
        val = row.get("value")
        if val is None or isinstance(val, bool):
            continue
        try:
            pm25 = float(val)
        except (TypeError, ValueError):
            continue
        if math.isnan(pm25) or pm25 < 0:
            continue
        ts_raw = ((row.get("period") or {}).get("datetimeFrom") or {}).get("utc")
        ts = parse_openmeteo_utc(ts_raw)
        if ts is None:
            continue
        sub_aqi = compute_sub_index("pm25", pm25, "µg/m³")
        hourly_items.append((ts, pm25, sub_aqi))
        daily_buckets.setdefault(ts.strftime("%Y-%m-%d"), []).append((pm25, sub_aqi))

    hourly_items.sort(key=lambda item: item[0])
    points_24h = [
        AirQualityTrendPoint(
            timestamp=ts,
            label=ts.strftime("%H:%M UTC"),
            pm25=round(pm25, 1),
            pm10=None,
            no2=None,
            o3=None,
            calculated_aqi=sub_aqi,
        )
        for ts, pm25, sub_aqi in hourly_items
        if ts >= cutoff_24h
    ]

    points_7d: List[AirQualityTrendPoint] = []
    for day_key in sorted(daily_buckets.keys())[-7:]:
        entries = daily_buckets[day_key]
        valid_p25 = [p for p, _ in entries]
        valid_aqi = [a for _, a in entries if a is not None]
        day_dt = datetime.strptime(day_key, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        points_7d.append(
            AirQualityTrendPoint(
                timestamp=day_dt,
                label=day_dt.strftime("%a"),
                pm25=round(sum(valid_p25) / len(valid_p25), 1) if valid_p25 else None,
                pm10=None,
                calculated_aqi=round(sum(valid_aqi) / len(valid_aqi)) if valid_aqi else None,
            )
        )
    return points_24h, points_7d


def salvage_partial_cache(
    *,
    cached_payload: dict,
    now: datetime,
    openaq_status: str,
    openaq_msg: str,
    om_aq_status: str,
    stations: List[MonitoringStation],
    pollutant_cards: List[PollutantReading],
    aqi_inputs: Dict[str, Tuple[Optional[float], str]],
    weather_dict: dict,
    trend_24h: List[AirQualityTrendPoint],
    trend_7d: List[AirQualityTrendPoint],
) -> tuple[
    str,
    List[MonitoringStation],
    List[PollutantReading],
    Dict[str, Tuple[Optional[float], str]],
    dict,
    List[AirQualityTrendPoint],
    List[AirQualityTrendPoint],
    bool,
]:
    """Preserve prior valid cached weather, trends, pollutants, or stations on partial outages."""
    used_stale_fallback = False

    if openaq_status in ("upstream_error", "rate_limited") and not stations and cached_payload.get("stations"):
        stations = [MonitoringStation(**dict(st)) for st in cached_payload["stations"]]
        openaq_msg = f"{openaq_msg} Showing last cached station list."
        used_stale_fallback = True

    if om_aq_status != "ok" and cached_payload.get("pollutants"):
        cached_by_param = {
            p.get("parameter"): p
            for p in cached_payload["pollutants"]
            if isinstance(p, dict) and p.get("parameter")
        }
        for idx, card in enumerate(pollutant_cards):
            if card.is_available:
                continue
            cached_p = cached_by_param.get(card.parameter)
            if cached_p and cached_p.get("is_available") and cached_p.get("value") is not None:
                updated_p = dict(cached_p)
                updated_p["is_stale"] = True
                recomputed = recompute_freshness_minutes(updated_p.get("measured_at"), now)
                if recomputed is not None:
                    updated_p["freshness_minutes"] = recomputed
                pollutant_cards[idx] = PollutantReading(**updated_p)
                aqi_inputs[card.parameter] = (float(updated_p["value"]), str(updated_p["unit"]))
                used_stale_fallback = True

    cached_weather = cached_payload.get("weather")
    if not weather_dict.get("is_available") and isinstance(cached_weather, dict) and cached_weather.get("is_available"):
        weather_dict = dict(cached_weather)
        recomputed_w = recompute_freshness_minutes(weather_dict.get("measured_at"), now)
        if recomputed_w is not None:
            weather_dict["freshness_minutes"] = recomputed_w
        base_label = str(weather_dict.get("weather_label") or "Weather").replace(" (cached fallback)", "")
        weather_dict["weather_label"] = f"{base_label} (cached fallback)"
        used_stale_fallback = True

    if om_aq_status != "ok":
        if not trend_24h and cached_payload.get("trend_24h"):
            trend_24h = [AirQualityTrendPoint(**pt) for pt in cached_payload["trend_24h"]]
            used_stale_fallback = True
        if not trend_7d and cached_payload.get("trend_7d"):
            trend_7d = [AirQualityTrendPoint(**pt) for pt in cached_payload["trend_7d"]]
            used_stale_fallback = True

    return (
        openaq_msg,
        stations,
        pollutant_cards,
        aqi_inputs,
        weather_dict,
        trend_24h,
        trend_7d,
        used_stale_fallback,
    )


def prepare_stations_and_sensors(
    lat: float, lon: float, raw_stations: List[dict]
) -> Tuple[List[dict], List[MonitoringStation], List[int]]:
    """Sort discovered OpenAQ stations by distance and extract active PM2.5 sensor IDs."""
    enriched: List[dict] = []
    for st in raw_stations:
        st_copy = dict(st)
        st_copy["distance_km"] = haversine_km(lat, lon, st_copy["lat"], st_copy["lon"])
        enriched.append(st_copy)
    enriched.sort(key=lambda s: s["distance_km"])
    pm25_sensor_ids = [
        sid
        for sid in (st.pop("_pm25_sensor_id", None) for st in enriched)
        if sid is not None
    ]
    return enriched, [MonitoringStation(**s) for s in enriched], pm25_sensor_ids


def compute_cache_policy(
    *,
    now: datetime,
    settings: Settings,
    used_stale_fallback: bool,
    weather_dict: dict,
    trend_24h: List[AirQualityTrendPoint],
    openaq_status: str,
    om_aq_status: str,
    om_weather_status: str,
) -> Tuple[datetime, float]:
    """Select MongoDB freshness expiry and L1 memory TTL matching provider health."""
    needs_fast_retry = (
        used_stale_fallback
        or not weather_dict.get("is_available")
        or not trend_24h
        or openaq_status in ("upstream_error", "rate_limited")
    )
    using_backup_only = not needs_fast_retry and (om_aq_status != "ok" or om_weather_status != "ok")
    if needs_fast_retry:
        return now + timedelta(seconds=ENV_DEGRADED_TTL_SECONDS), ENV_DEGRADED_L1_TTL_SECONDS
    if using_backup_only:
        return now + timedelta(minutes=5), 60.0
    return now + timedelta(minutes=max(5, settings.env_cache_ttl_minutes)), ENV_L1_TTL_SECONDS


def persist_snapshot_cache(
    *,
    db: Optional[Database],
    snapshot: EnvironmentalSnapshotResponse,
    location_key: str,
    now: datetime,
    expires_at: datetime,
    l1_cache: Dict[Tuple[int, str], Tuple[float, dict]],
    use_l1: bool,
    l1_key: Tuple[int, str],
    l1_ttl: float,
) -> None:
    """Persist serialized snapshot into MongoDB retention cache and bounded L1 dict."""
    if db is None:
        return
    serialized_payload = snapshot.model_dump(mode="json")
    cache_record = {
        "location_key": location_key,
        "fetched_at": now,
        "expires_at": expires_at,
        "retain_until": now + timedelta(days=7),
        "payload": serialized_payload,
    }
    db["environmental_snapshots"].update_one(
        {"location_key": location_key},
        {"$set": cache_record},
        upsert=True,
    )
    if use_l1:
        if len(l1_cache) >= 128:
            oldest_key = min(l1_cache, key=lambda k: l1_cache[k][0])
            l1_cache.pop(oldest_key, None)
        l1_cache[l1_key] = (monotonic() + l1_ttl, serialized_payload)
