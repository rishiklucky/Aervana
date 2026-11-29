"""Environmental data orchestration: cache-first MongoDB TTL, live API fusion, and fallbacks."""

import asyncio
import math
from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Dict, List, Optional, Tuple

from fastapi import status
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.environment import (
    AirQualityTrendPoint,
    AqiSummary,
    EnvironmentalSnapshotResponse,
    MonitoringStation,
    PollutantReading,
    SourceDiagnostics,
    StationDiscoveryResponse,
    WeatherSummary,
)
from app.services.engine.aqi_calculator import (
    calculate_overall_aqi,
    classify_aqi,
    compute_sub_index,
)
from app.services.external.openaq_client import OpenAQClient
from app.services.external.openmeteo_client import (
    OpenMeteoClient,
    parse_openmeteo_utc,
)
from app.utils.geo import haversine_km, make_grid_key

POLLUTANT_META = [
    ("pm25", "PM2.5", "pm2_5", "µg/m³", "Fine inhalable particles that penetrate deep into lungs."),
    ("pm10", "PM10", "pm10", "µg/m³", "Coarse particles from road dust, pollen, and construction."),
    ("no2", "NO₂", "nitrogen_dioxide", "µg/m³", "Nitrogen dioxide largely emitted by urban vehicle traffic."),
    ("o3", "O₃", "ozone", "µg/m³", "Ground-level ozone formed under sunlight from precursor gases."),
    ("so2", "SO₂", "sulphur_dioxide", "µg/m³", "Sulfur dioxide associated with fuel and industrial combustion."),
    ("co", "CO", "carbon_monoxide", "mg/m³", "Carbon monoxide from incomplete combustion; converted cleanly to mg/m³."),
]


def _pick_station_reading(
    stations: List[dict], parameter: str
) -> Optional[Tuple[dict, dict]]:
    """Find the freshest non-stale measurement for `parameter` from nearest station."""
    for station in stations:
        for m in station.get("measurements", []):
            if m["parameter"] == parameter and not m.get("is_stale"):
                return station, m
    return None


def _build_pollutant_cards(
    stations: List[dict],
    raw_openmeteo_aq: Optional[dict],
) -> Tuple[List[PollutantReading], Dict[str, Tuple[Optional[float], str]]]:
    """Assemble all 6 pollutant cards prioritizing measured OpenAQ readings with CAMS fallback."""
    now = datetime.now(timezone.utc)
    om_current = (raw_openmeteo_aq or {}).get("current") or {}
    om_time = parse_openmeteo_utc(om_current.get("time"))
    om_freshness = max(0, int((now - om_time).total_seconds() // 60)) if om_time else None

    cards: List[PollutantReading] = []
    aqi_inputs: Dict[str, Tuple[Optional[float], str]] = {}

    for param, display_name, om_field, default_unit, desc in POLLUTANT_META:
        station_hit = _pick_station_reading(stations, param)

        if station_hit is not None:
            st, m = station_hit
            val = m["value"]
            unit = m["unit"]
            sub_idx = compute_sub_index(param, val, unit)
            cat = classify_aqi(sub_idx)
            aqi_inputs[param] = (val, unit)
            cards.append(
                PollutantReading(
                    parameter=param,
                    display_name=display_name,
                    value=round(val, 2),
                    unit=unit,
                    sub_index_aqi=sub_idx,
                    category=cat.label,
                    severity=cat.severity,
                    is_available=True,
                    is_stale=bool(m.get("is_stale", False)),
                    measured_at=m.get("measured_at"),
                    freshness_minutes=m.get("freshness_minutes"),
                    source=f"{st['name']} ({st['provider']})",
                    source_type="station_measured",
                    description=desc,
                )
            )
            continue

        # Fallback to Open-Meteo CAMS regional model if available
        om_val = om_current.get(om_field)
        if om_val is not None and not isinstance(om_val, bool):
            try:
                numeric_om = float(om_val)
            except (TypeError, ValueError):
                numeric_om = float("nan")
            if not math.isnan(numeric_om) and numeric_om >= 0:
                display_val = numeric_om / 1000.0 if param == "co" else numeric_om
                display_unit = "mg/m³" if param == "co" else default_unit
                sub_idx = compute_sub_index(param, display_val, display_unit)
                cat = classify_aqi(sub_idx)
                aqi_inputs[param] = (display_val, display_unit)
                cards.append(
                    PollutantReading(
                        parameter=param,
                        display_name=display_name,
                        value=round(display_val, 3 if param == "co" else 1),
                        unit=display_unit,
                        sub_index_aqi=sub_idx,
                        category=cat.label,
                        severity=cat.severity,
                        is_available=True,
                        is_stale=om_freshness is not None and om_freshness > 180,
                        measured_at=om_time,
                        freshness_minutes=om_freshness,
                        source="Open-Meteo CAMS Regional Model (CC BY 4.0)",
                        source_type="regional_model",
                        description=desc,
                    )
                )
                continue

        # Missing / unavailable state (never invent measurements)
        cards.append(
            PollutantReading(
                parameter=param,
                display_name=display_name,
                value=None,
                unit=default_unit,
                sub_index_aqi=None,
                category="No reading",
                severity="info",
                is_available=False,
                is_stale=False,
                measured_at=None,
                freshness_minutes=None,
                source="Measurement unavailable",
                source_type="unavailable",
                description=f"{display_name} reading is currently unavailable from local stations and regional feed.",
            )
        )

    return cards, aqi_inputs


def _build_trends(raw_openmeteo_aq: Optional[dict]) -> Tuple[List[AirQualityTrendPoint], List[AirQualityTrendPoint]]:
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


def _build_trends_from_openaq_hours(rows: List[dict]) -> Tuple[List[AirQualityTrendPoint], List[AirQualityTrendPoint]]:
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


async def search_locations(
    query: str,
    settings: Settings,
    openmeteo_client: OpenMeteoClient | None = None,
) -> List[dict]:
    client = openmeteo_client or OpenMeteoClient(settings)
    try:
        results = await client.search_locations(query)
    except Exception as exc:
        raise AervanaException(
            code="GEOCODING_UNAVAILABLE",
            message="Location lookup service is temporarily unavailable.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    if not results:
        raise AervanaException(
            code="LOCATION_NOT_FOUND",
            message=f"No matching location found for '{query.strip()}'.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return results


_ENV_L1_CACHE: Dict[Tuple[int, str], Tuple[float, dict]] = {}
_ENV_L1_TTL_SECONDS = 120.0
_ENV_DEGRADED_L1_TTL_SECONDS = 15.0
_ENV_DEGRADED_TTL_SECONDS = 60
_IN_FLIGHT_LOCKS: Dict[str, asyncio.Lock] = {}


def _recompute_freshness_minutes(measured_at: object, now: datetime) -> Optional[int]:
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


def _is_snapshot_degraded(payload: dict) -> bool:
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


def _is_cached_snapshot_reusable(cached_doc: dict, now: datetime) -> bool:
    """Verify TTL and force quick retry on degraded or pre-fix empty-weather cache records."""
    expires_at = cached_doc.get("expires_at")
    if isinstance(expires_at, datetime) and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if not (isinstance(expires_at, datetime) and expires_at > now):
        return False

    payload = cached_doc.get("payload") or {}
    if not _is_snapshot_degraded(payload):
        return True

    fetched_at = cached_doc.get("fetched_at")
    if isinstance(fetched_at, datetime):
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        return (now - fetched_at) < timedelta(seconds=_ENV_DEGRADED_TTL_SECONDS)
    return False


def _salvage_partial_cache(
    *,
    cached_payload: dict,
    now: datetime,
    openaq_status: str,
    openaq_msg: str,
    om_aq_status: str,
    enriched_station_dicts: List[dict],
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
        enriched_station_dicts = [dict(st) for st in cached_payload["stations"]]
        stations = [MonitoringStation(**st) for st in enriched_station_dicts]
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
                recomputed = _recompute_freshness_minutes(updated_p.get("measured_at"), now)
                if recomputed is not None:
                    updated_p["freshness_minutes"] = recomputed
                pollutant_cards[idx] = PollutantReading(**updated_p)
                aqi_inputs[card.parameter] = (float(updated_p["value"]), str(updated_p["unit"]))
                used_stale_fallback = True

    cached_weather = cached_payload.get("weather")
    if not weather_dict.get("is_available") and isinstance(cached_weather, dict) and cached_weather.get("is_available"):
        weather_dict = dict(cached_weather)
        recomputed_w = _recompute_freshness_minutes(weather_dict.get("measured_at"), now)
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


def clear_environment_l1_cache() -> None:
    """Clear in-memory environment L1 cache (primarily for isolated tests)."""
    _ENV_L1_CACHE.clear()


def _get_location_lock(location_key: str) -> asyncio.Lock:
    if len(_IN_FLIGHT_LOCKS) > 256:
        unlocked = [k for k, lock in _IN_FLIGHT_LOCKS.items() if not lock.locked()]
        for k in unlocked:
            del _IN_FLIGHT_LOCKS[k]
    lock = _IN_FLIGHT_LOCKS.get(location_key)
    if lock is None:
        lock = asyncio.Lock()
        _IN_FLIGHT_LOCKS[location_key] = lock
    return lock


async def get_current_environment(
    db: Optional[Database],
    settings: Settings,
    lat: float,
    lon: float,
    location_name: str,
    force_refresh: bool = False,
    openaq_client: OpenAQClient | None = None,
    openmeteo_client: OpenMeteoClient | None = None,
) -> EnvironmentalSnapshotResponse:
    """Retrieve live or TTL-cached air quality, weather, and OpenAQ monitoring stations."""
    location_key = make_grid_key(lat, lon)
    use_l1 = openaq_client is None and openmeteo_client is None and db is not None
    l1_key = (id(db) if db is not None else 0, location_key)

    if use_l1 and not force_refresh:
        cached_l1 = _ENV_L1_CACHE.get(l1_key)
        if cached_l1 and monotonic() < cached_l1[0]:
            payload = dict(cached_l1[1])
            payload["location_name"] = location_name
            payload["diagnostics"] = {**payload["diagnostics"], "cache_hit": True}
            return EnvironmentalSnapshotResponse(**payload)

    lock = _get_location_lock(f"{l1_key[0]}:{location_key}") if use_l1 else None
    if lock is not None:
        async with lock:
            return await _resolve_environment_locked(
                db=db,
                settings=settings,
                lat=lat,
                lon=lon,
                location_name=location_name,
                location_key=location_key,
                force_refresh=force_refresh,
                use_l1=use_l1,
                l1_key=l1_key,
                openaq_client=openaq_client,
                openmeteo_client=openmeteo_client,
            )

    return await _resolve_environment_locked(
        db=db,
        settings=settings,
        lat=lat,
        lon=lon,
        location_name=location_name,
        location_key=location_key,
        force_refresh=force_refresh,
        use_l1=use_l1,
        l1_key=l1_key,
        openaq_client=openaq_client,
        openmeteo_client=openmeteo_client,
    )


def _prepare_stations_and_sensors(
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


def _compute_cache_policy(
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
        return now + timedelta(seconds=_ENV_DEGRADED_TTL_SECONDS), _ENV_DEGRADED_L1_TTL_SECONDS
    if using_backup_only:
        return now + timedelta(minutes=5), 60.0
    return now + timedelta(minutes=max(5, settings.env_cache_ttl_minutes)), _ENV_L1_TTL_SECONDS


def _persist_snapshot_cache(
    *,
    db: Optional[Database],
    snapshot: EnvironmentalSnapshotResponse,
    location_key: str,
    now: datetime,
    expires_at: datetime,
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
        if len(_ENV_L1_CACHE) >= 128:
            oldest_key = min(_ENV_L1_CACHE, key=lambda k: _ENV_L1_CACHE[k][0])
            _ENV_L1_CACHE.pop(oldest_key, None)
        _ENV_L1_CACHE[l1_key] = (monotonic() + l1_ttl, serialized_payload)


async def _resolve_environment_locked(
    *,
    db: Optional[Database],
    settings: Settings,
    lat: float,
    lon: float,
    location_name: str,
    location_key: str,
    force_refresh: bool,
    use_l1: bool,
    l1_key: Tuple[int, str],
    openaq_client: OpenAQClient | None,
    openmeteo_client: OpenMeteoClient | None,
) -> EnvironmentalSnapshotResponse:
    now = datetime.now(timezone.utc)

    # 1. L1 + MongoDB Cache-first lookup
    if use_l1 and not force_refresh:
        cached_l1 = _ENV_L1_CACHE.get(l1_key)
        if cached_l1 and monotonic() < cached_l1[0]:
            payload = dict(cached_l1[1])
            payload["location_name"] = location_name
            payload["diagnostics"] = {**payload["diagnostics"], "cache_hit": True}
            return EnvironmentalSnapshotResponse(**payload)

    cached_doc: Optional[dict] = None
    if db is not None:
        cached_doc = db["environmental_snapshots"].find_one({"location_key": location_key})
        if cached_doc and not force_refresh and _is_cached_snapshot_reusable(cached_doc, now):
            payload = dict(cached_doc["payload"])
            payload["location_name"] = location_name
            payload["diagnostics"] = {**payload["diagnostics"], "cache_hit": True}
            if use_l1:
                l1_ttl = _ENV_DEGRADED_L1_TTL_SECONDS if _is_snapshot_degraded(payload) else _ENV_L1_TTL_SECONDS
                _ENV_L1_CACHE[l1_key] = (monotonic() + l1_ttl, payload)
            return EnvironmentalSnapshotResponse(**payload)

    # 2. Concurrent live upstream calls
    aq_client = openaq_client or OpenAQClient(settings)
    om_client = openmeteo_client or OpenMeteoClient(settings)
    (openaq_status, openaq_msg, raw_stations), (om_aq_status, raw_om_aq), weather_result = await asyncio.gather(
        aq_client.discover_stations_and_latest(lat, lon, radius_km=25, limit=8),
        om_client.fetch_air_quality(lat, lon),
        om_client.fetch_weather_with_fallback(lat, lon),
    )
    om_weather_status, weather_dict = weather_result
    enriched_station_dicts, stations, pm25_sensor_ids = _prepare_stations_and_sensors(lat, lon, raw_stations)

    # 3. Graceful stale cache fallback if all live AQ & weather providers failed without backup
    if openaq_status != "ok" and om_aq_status != "ok" and not weather_dict.get("is_available"):
        if cached_doc is not None:
            stale_payload = dict(cached_doc["payload"])
            stale_payload["location_name"] = location_name
            stale_payload["diagnostics"] = {**stale_payload["diagnostics"], "cache_hit": True, "is_stale": True}
            return EnvironmentalSnapshotResponse(**stale_payload)
        raise AervanaException(
            code="UPSTREAM_ENVIRONMENTAL_UNAVAILABLE",
            message="Live air quality and weather providers are temporarily unreachable.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    # 4. Unit validation, partial cache salvage, and OpenAQ hourly trend backfill
    pollutant_cards, aqi_inputs = _build_pollutant_cards(enriched_station_dicts, raw_om_aq)
    trend_24h, trend_7d = _build_trends(raw_om_aq)
    used_stale_fallback = False

    if cached_doc is not None and isinstance(cached_doc.get("payload"), dict):
        (
            openaq_msg,
            stations,
            pollutant_cards,
            aqi_inputs,
            weather_dict,
            trend_24h,
            trend_7d,
            used_stale_fallback,
        ) = _salvage_partial_cache(
            cached_payload=cached_doc["payload"],
            now=now,
            openaq_status=openaq_status,
            openaq_msg=openaq_msg,
            om_aq_status=om_aq_status,
            enriched_station_dicts=enriched_station_dicts,
            stations=stations,
            pollutant_cards=pollutant_cards,
            aqi_inputs=aqi_inputs,
            weather_dict=weather_dict,
            trend_24h=trend_24h,
            trend_7d=trend_7d,
        )

    if (
        om_aq_status != "ok"
        and not trend_24h
        and openaq_status == "ok"
        and pm25_sensor_ids
        and (aq_client.transport is None or openaq_client is not None)
    ):
        try:
            openaq_hours = await asyncio.wait_for(aq_client.fetch_pm25_hourly_history(pm25_sensor_ids), timeout=3.5)
            fb_24h, fb_7d = _build_trends_from_openaq_hours(openaq_hours)
            if fb_24h:
                trend_24h = fb_24h
            if fb_7d and not trend_7d:
                trend_7d = fb_7d
        except (asyncio.TimeoutError, Exception):
            pass

    aqi_dict = calculate_overall_aqi(aqi_inputs)
    expires_at, l1_ttl = _compute_cache_policy(
        now=now,
        settings=settings,
        used_stale_fallback=used_stale_fallback,
        weather_dict=weather_dict,
        trend_24h=trend_24h,
        openaq_status=openaq_status,
        om_aq_status=om_aq_status,
        om_weather_status=om_weather_status,
    )

    attributions = ["Open-Meteo Air Quality & Weather (CC BY 4.0)"]
    if "MET Norway" in str(weather_dict.get("source") or ""):
        attributions.append("MET Norway Locationforecast 2.0 (CC BY 4.0)")
    if stations:
        attributions.insert(0, "OpenAQ API v3 Monitoring Stations")
    attributions.append("Map data © OpenStreetMap contributors")

    snapshot = EnvironmentalSnapshotResponse(
        location_key=location_key,
        location_name=location_name,
        lat=round(lat, 4),
        lon=round(lon, 4),
        aqi=AqiSummary(**aqi_dict),
        pollutants=pollutant_cards,
        weather=WeatherSummary(**weather_dict),
        stations=stations,
        trend_24h=trend_24h,
        trend_7d=trend_7d,
        diagnostics=SourceDiagnostics(
            openaq_status=openaq_status,
            openaq_message=openaq_msg,
            openmeteo_aq_status=om_aq_status,
            openmeteo_weather_status=om_weather_status,
            cache_hit=False,
            is_stale=used_stale_fallback,
            fetched_at=now,
            expires_at=expires_at,
            attributions=attributions,
        ),
    )

    _persist_snapshot_cache(
        db=db,
        snapshot=snapshot,
        location_key=location_key,
        now=now,
        expires_at=expires_at,
        use_l1=use_l1,
        l1_key=l1_key,
        l1_ttl=l1_ttl,
    )
    return snapshot


async def discover_nearby_stations(
    settings: Settings,
    lat: float,
    lon: float,
    location_name: str,
    radius_km: int = 25,
    openaq_client: OpenAQClient | None = None,
) -> StationDiscoveryResponse:
    """Discover real monitoring stations from OpenAQ v3 near coordinates."""
    aq_client = openaq_client or OpenAQClient(settings)
    openaq_status, openaq_msg, raw_stations = await aq_client.discover_stations_and_latest(
        lat, lon, radius_km=radius_km, limit=10
    )
    for st in raw_stations:
        st.pop("_pm25_sensor_id", None)
        st["distance_km"] = haversine_km(lat, lon, st["lat"], st["lon"])
    raw_stations.sort(key=lambda s: s["distance_km"])
    stations = [MonitoringStation(**s) for s in raw_stations]

    return StationDiscoveryResponse(
        location_name=location_name,
        lat=round(lat, 4),
        lon=round(lon, 4),
        radius_km=radius_km,
        openaq_status=openaq_status,
        openaq_message=openaq_msg,
        stations=stations,
        fetched_at=datetime.now(timezone.utc),
    )
