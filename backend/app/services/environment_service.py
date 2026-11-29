"""Environmental data orchestration: cache-first MongoDB TTL, live API fusion, and fallbacks."""

import asyncio
import logging
import math
from datetime import datetime, timezone
from time import monotonic
from typing import Dict, List, Optional, Tuple

from fastapi import status
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.environment import (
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
from app.services.env_cache import (
    ENV_DEGRADED_L1_TTL_SECONDS,
    ENV_L1_TTL_SECONDS,
    build_trends,
    build_trends_from_openaq_hours,
    compute_cache_policy,
    is_cached_snapshot_reusable,
    is_snapshot_degraded,
    persist_snapshot_cache,
    prepare_stations_and_sensors,
    salvage_partial_cache,
)
from app.services.external.openaq_client import OpenAQClient
from app.services.external.openmeteo_client import OpenMeteoClient, parse_openmeteo_utc
from app.utils.geo import haversine_km, make_grid_key

logger = logging.getLogger(__name__)

POLLUTANT_META = [
    ("pm25", "PM2.5", "pm2_5", "µg/m³", "Fine inhalable particles that penetrate deep into lungs."),
    ("pm10", "PM10", "pm10", "µg/m³", "Coarse particles from road dust, pollen, and construction."),
    ("no2", "NO₂", "nitrogen_dioxide", "µg/m³", "Nitrogen dioxide largely emitted by urban vehicle traffic."),
    ("o3", "O₃", "ozone", "µg/m³", "Ground-level ozone formed under sunlight from precursor gases."),
    ("so2", "SO₂", "sulphur_dioxide", "µg/m³", "Sulfur dioxide associated with fuel and industrial combustion."),
    ("co", "CO", "carbon_monoxide", "mg/m³", "Carbon monoxide from incomplete combustion; converted cleanly to mg/m³."),
]

_ENV_L1_CACHE: Dict[Tuple[int, str], Tuple[float, dict]] = {}
_IN_FLIGHT_LOCKS: Dict[str, asyncio.Lock] = {}


def clear_environment_l1_cache() -> None:
    """Clear in-memory environment L1 cache (primarily for isolated tests)."""
    _ENV_L1_CACHE.clear()


def _pick_station_reading(stations: List[dict], parameter: str) -> Optional[Tuple[dict, dict]]:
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
            val, unit = m["value"], m["unit"]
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


async def search_locations(
    query: str,
    settings: Settings,
    openmeteo_client: OpenMeteoClient | None = None,
) -> List[dict]:
    """Resolve user query into normalized global location options via Open-Meteo or Nominatim."""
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


def _get_location_lock(location_key: str) -> asyncio.Lock:
    """Return or create bounded per-grid async lock preventing duplicate upstream bursts."""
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
    """Resolve snapshot via cache lookup, concurrent upstream fetches, and partial salvage."""
    now = datetime.now(timezone.utc)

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
        if cached_doc and not force_refresh and is_cached_snapshot_reusable(cached_doc, now):
            payload = dict(cached_doc["payload"])
            payload["location_name"] = location_name
            payload["diagnostics"] = {**payload["diagnostics"], "cache_hit": True}
            if use_l1:
                l1_ttl = ENV_DEGRADED_L1_TTL_SECONDS if is_snapshot_degraded(payload) else ENV_L1_TTL_SECONDS
                _ENV_L1_CACHE[l1_key] = (monotonic() + l1_ttl, payload)
            return EnvironmentalSnapshotResponse(**payload)

    aq_client = openaq_client or OpenAQClient(settings)
    om_client = openmeteo_client or OpenMeteoClient(settings)
    (openaq_status, openaq_msg, raw_stations), (om_aq_status, raw_om_aq), weather_result = await asyncio.gather(
        aq_client.discover_stations_and_latest(lat, lon, radius_km=25, limit=8),
        om_client.fetch_air_quality(lat, lon),
        om_client.fetch_weather_with_fallback(lat, lon),
    )
    om_weather_status, weather_dict = weather_result
    enriched_station_dicts, stations, pm25_sensor_ids = prepare_stations_and_sensors(lat, lon, raw_stations)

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

    pollutant_cards, aqi_inputs = _build_pollutant_cards(enriched_station_dicts, raw_om_aq)
    trend_24h, trend_7d = build_trends(raw_om_aq)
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
        ) = salvage_partial_cache(
            cached_payload=cached_doc["payload"],
            now=now,
            openaq_status=openaq_status,
            openaq_msg=openaq_msg,
            om_aq_status=om_aq_status,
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
            fb_24h, fb_7d = build_trends_from_openaq_hours(openaq_hours)
            if fb_24h:
                trend_24h = fb_24h
            if fb_7d and not trend_7d:
                trend_7d = fb_7d
        except (asyncio.TimeoutError, Exception) as exc:
            logger.warning("OpenAQ hourly trend fallback skipped: %s", exc.__class__.__name__)

    aqi_dict = calculate_overall_aqi(aqi_inputs)
    expires_at, l1_ttl = compute_cache_policy(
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

    persist_snapshot_cache(
        db=db,
        snapshot=snapshot,
        location_key=location_key,
        now=now,
        expires_at=expires_at,
        l1_cache=_ENV_L1_CACHE,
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
