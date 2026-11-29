"""OpenAQ API v3 client for real monitoring station discovery and latest readings."""

import asyncio
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

TRACKED_PARAMETERS = {"pm25", "pm10", "no2", "so2", "o3", "co"}
PARAMETER_DISPLAY = {
    "pm25": "PM2.5",
    "pm10": "PM10",
    "no2": "NO₂",
    "so2": "SO₂",
    "o3": "O₃",
    "co": "CO",
}


def _parse_utc_datetime(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _is_valid_coordinate(lat: Any, lon: Any) -> bool:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    return (
        not math.isnan(lat_f)
        and not math.isnan(lon_f)
        and -90.0 <= lat_f <= 90.0
        and -180.0 <= lon_f <= 180.0
    )


class OpenAQClient:
    """Async OpenAQ v3 REST client respecting X-API-Key auth and rate limits."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.base_url = settings.openaq_base_url.rstrip("/")
        self.api_key = settings.openaq_api_key.strip()
        self.transport = transport
        self.last_rate_limit: Dict[str, Optional[str]] = {}

    def _capture_rate_headers(self, headers: httpx.Headers) -> None:
        self.last_rate_limit = {
            "limit": headers.get("x-ratelimit-limit"),
            "remaining": headers.get("x-ratelimit-remaining"),
            "reset": headers.get("x-ratelimit-reset"),
        }

    async def discover_stations_and_latest(
        self,
        lat: float,
        lon: float,
        radius_km: int = 25,
        limit: int = 8,
    ) -> Tuple[str, str, List[dict]]:
        """Query nearby OpenAQ v3 locations and fetch latest readings for top stations.

        Returns (status_code, status_message, normalized_station_dicts).
        """
        if not self.api_key:
            return (
                "api_key_required",
                "OpenAQ v3 requires an API key (OPENAQ_API_KEY) for live station telemetry.",
                [],
            )

        radius_m = max(1000, min(25000, int(radius_km * 1000)))
        headers = {"X-API-Key": self.api_key, "Accept": "application/json"}
        timeout = httpx.Timeout(connect=4.0, read=8.0, write=4.0, pool=4.0)

        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
            transport=self.transport,
        ) as client:
            try:
                loc_resp = await client.get(
                    "/locations",
                    params={
                        "coordinates": f"{lat:.4f},{lon:.4f}",
                        "radius": radius_m,
                        "limit": max(20, min(40, limit * 3)),
                    },
                )
                self._capture_rate_headers(loc_resp.headers)
            except httpx.HTTPError as exc:
                logger.warning("OpenAQ v3 location lookup failed: %s", exc.__class__.__name__)
                return ("upstream_error", "OpenAQ v3 could not be reached right now.", [])

            if loc_resp.status_code in (401, 403):
                return ("invalid_api_key", "OpenAQ v3 rejected OPENAQ_API_KEY.", [])
            if loc_resp.status_code == 429:
                return ("rate_limited", "OpenAQ v3 rate limit reached; try again shortly.", [])
            if loc_resp.status_code >= 400:
                return ("upstream_error", f"OpenAQ v3 returned HTTP {loc_resp.status_code}.", [])

            raw_results = loc_resp.json().get("results") or []
            valid_locations = [
                loc
                for loc in raw_results
                if _is_valid_coordinate(
                    (loc.get("coordinates") or {}).get("latitude"),
                    (loc.get("coordinates") or {}).get("longitude"),
                )
            ]
            if not valid_locations:
                return (
                    "no_stations_nearby",
                    f"No active OpenAQ v3 monitoring stations found within {radius_km} km.",
                    [],
                )

            # Prioritize active/recently reporting stations before legacy inactive monitors
            def _sort_key(loc: dict):
                dt_last = _parse_utc_datetime((loc.get("datetimeLast") or {}).get("utc"))
                ts_score = dt_last.timestamp() if dt_last else 0.0
                return ts_score

            valid_locations.sort(key=_sort_key, reverse=True)
            top_locations = valid_locations[: min(6, limit)]
            semaphore = asyncio.Semaphore(3)
            latest_tasks = [
                self._fetch_location_latest(client, loc["id"], semaphore) for loc in top_locations
            ]
            latest_outcomes = await asyncio.gather(*latest_tasks)
            latest_results = [rows for _, rows in latest_outcomes]
            if top_locations and all(status_code == "rate_limited" for status_code, _ in latest_outcomes):
                return ("rate_limited", "OpenAQ v3 rate limit reached; try again shortly.", [])

            stations: List[dict] = []
            now = datetime.now(timezone.utc)
            for loc, latest_rows in zip(top_locations, latest_results):
                sensor_map = self._build_sensor_map(loc.get("sensors") or [])
                by_param: Dict[str, dict] = {}
                newest_ts: Optional[datetime] = None

                for row in latest_rows:
                    sensor_id = row.get("sensorsId")
                    sensor_meta = sensor_map.get(sensor_id)
                    if not sensor_meta:
                        continue
                    param = sensor_meta["parameter"]
                    if param not in TRACKED_PARAMETERS:
                        continue
                    val = row.get("value")
                    if val is None or isinstance(val, bool):
                        continue
                    try:
                        numeric_val = float(val)
                    except (TypeError, ValueError):
                        continue
                    if math.isnan(numeric_val) or numeric_val < 0:
                        continue

                    measured_dt = _parse_utc_datetime((row.get("datetime") or {}).get("utc"))
                    freshness = (
                        max(0, int((now - measured_dt).total_seconds() // 60))
                        if measured_dt
                        else None
                    )
                    is_stale = freshness is not None and freshness > 360
                    if measured_dt and (newest_ts is None or measured_dt > newest_ts):
                        newest_ts = measured_dt

                    candidate = {
                        "parameter": param,
                        "display_name": sensor_meta["display_name"],
                        "value": round(numeric_val, 3),
                        "unit": sensor_meta["units"],
                        "measured_at": measured_dt,
                        "freshness_minutes": freshness,
                        "is_stale": is_stale,
                    }
                    existing = by_param.get(param)
                    if existing is None or (
                        measured_dt is not None
                        and (existing["measured_at"] is None or measured_dt > existing["measured_at"])
                    ):
                        by_param[param] = candidate

                measurements = list(by_param.values())
                pm25_sensor_id = None
                for sid, smeta in sensor_map.items():
                    if smeta["parameter"] == "pm25":
                        pm25_sensor_id = int(sid)
                        break

                coords = loc["coordinates"]
                provider_name = (loc.get("provider") or {}).get("name") or "OpenAQ Community"
                stations.append(
                    {
                        "station_id": int(loc["id"]),
                        "name": loc.get("name") or f"Station {loc['id']}",
                        "locality": loc.get("locality"),
                        "country": (loc.get("country") or {}).get("name"),
                        "provider": provider_name,
                        "owner": (loc.get("owner") or {}).get("name"),
                        "is_monitor": bool(loc.get("isMonitor", True)),
                        "is_mobile": bool(loc.get("isMobile", False)),
                        "lat": float(coords["latitude"]),
                        "lon": float(coords["longitude"]),
                        "measurements": measurements,
                        "last_updated": newest_ts,
                        "source": f"OpenAQ v3 · {provider_name}",
                        "_pm25_sensor_id": pm25_sensor_id,
                    }
                )

            return ("ok", f"Retrieved {len(stations)} nearby OpenAQ v3 station(s).", stations)

    async def fetch_pm25_hourly_history(self, sensor_ids: List[int]) -> List[dict]:
        """Fetch recent hourly PM2.5 averages from active OpenAQ sensors as a trend fallback."""
        unique_ids = [int(sid) for sid in dict.fromkeys(sensor_ids) if sid]
        if not self.api_key or not unique_ids:
            return []

        since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        headers = {"X-API-Key": self.api_key, "Accept": "application/json"}
        timeout = httpx.Timeout(connect=2.5, read=3.0, write=2.0, pool=2.0)

        async def _query_one(client: httpx.AsyncClient, sid: int) -> List[dict]:
            try:
                resp = await client.get(
                    f"/sensors/{sid}/hours",
                    params={"datetime_from": since, "limit": 200},
                )
                if resp.status_code == 200:
                    return resp.json().get("results") or []
            except httpx.HTTPError as exc:
                logger.warning("OpenAQ hourly history query failed for sensor %s: %s", sid, exc.__class__.__name__)
            return []

        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
            transport=self.transport,
        ) as client:
            batches = await asyncio.gather(*[_query_one(client, sid) for sid in unique_ids[:3]])

        best: List[dict] = []
        for rows in batches:
            if len(rows) > len(best):
                best = rows
        return best

    async def _fetch_location_latest(
        self, client: httpx.AsyncClient, location_id: int, semaphore: asyncio.Semaphore
    ) -> Tuple[str, List[dict]]:
        async with semaphore:
            for attempt in range(2):
                try:
                    resp = await client.get(f"/locations/{location_id}/latest")
                    if resp.status_code == 200:
                        return ("ok", resp.json().get("results") or [])
                    if resp.status_code == 429:
                        if attempt == 0 and self.transport is None:
                            await asyncio.sleep(0.4)
                            continue
                        return ("rate_limited", [])
                    if resp.status_code >= 500 and attempt == 0:
                        if self.transport is None:
                            await asyncio.sleep(0.2)
                        continue
                    return ("upstream_error", [])
                except httpx.HTTPError:
                    if attempt == 0 and self.transport is None:
                        await asyncio.sleep(0.2)
                        continue
                    return ("upstream_error", [])
        return ("upstream_error", [])

    @staticmethod
    def _build_sensor_map(sensors: List[dict]) -> Dict[int, dict]:
        mapping: Dict[int, dict] = {}
        for sensor in sensors:
            sid = sensor.get("id")
            param = sensor.get("parameter") or {}
            name = str(param.get("name") or "").lower().strip()
            if sid is None or not name:
                continue
            mapping[int(sid)] = {
                "parameter": name,
                "units": str(param.get("units") or "µg/m³"),
                "display_name": str(param.get("displayName") or PARAMETER_DISPLAY.get(name, name.upper())),
            }
        return mapping
