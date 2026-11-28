"""Open-Meteo async clients for Geocoding, Air Quality (CAMS), and Weather Forecast."""

import asyncio
import logging
from datetime import datetime, timezone
from time import monotonic
from typing import Any, List, Optional, Tuple

import httpx

from app.core.config import Settings
from app.utils.geo import degrees_to_compass

logger = logging.getLogger(__name__)

WMO_WEATHER_LABELS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog / Winter mist",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    80: "Light rain showers",
    81: "Moderate rain showers",
    95: "Thunderstorm",
}


def parse_openmeteo_utc(raw: Optional[str]) -> Optional[datetime]:
    """Parse ISO-8601 GMT timestamp returned by Open-Meteo APIs."""
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _safe_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return None if num != num else num


class OpenMeteoClient:
    """Async client wrapping Open-Meteo Geocoding, Air Quality, and Weather APIs."""

    _GEOCODE_CACHE: dict[tuple[str, int], tuple[float, List[dict]]] = {}
    _GEOCODE_TTL_SECONDS = 24 * 60 * 60

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.aq_url = settings.openmeteo_air_quality_url
        self.weather_url = settings.openmeteo_forecast_url
        self.geocoding_url = settings.openmeteo_geocoding_url
        self.transport = transport

    async def search_locations(self, query: str, limit: int = 6) -> List[dict]:
        """Resolve city or neighborhood text via Open-Meteo Geocoding API with 24h cache."""
        cleaned = " ".join(query.strip().split())
        if len(cleaned) < 2:
            return []
        bounded_limit = max(1, min(10, limit))
        cache_key = (cleaned.lower(), bounded_limit)
        now = monotonic()
        if self.transport is None:
            cached = self._GEOCODE_CACHE.get(cache_key)
            if cached and now < cached[0]:
                return [dict(item) for item in cached[1]]

        status_code, payload = await self._get_with_retry(
            self.geocoding_url,
            params={"name": cleaned, "count": bounded_limit, "language": "en", "format": "json"},
            retries=2,
            timeout_connect=4.0,
            timeout_read=8.0,
        )
        if status_code != "ok" or payload is None:
            raise RuntimeError(f"Open-Meteo geocoding unavailable ({status_code})")
        results = payload.get("results") or []

        formatted: List[dict] = []
        for item in results:
            city = item.get("name") or cleaned
            admin = item.get("admin1") or ""
            country = item.get("country") or ""
            display_parts = [city]
            if admin and admin.lower() != city.lower():
                display_parts.append(admin)
            formatted.append(
                {
                    "name": " · ".join(display_parts),
                    "city": city,
                    "zone": admin or city,
                    "country": country or "Global",
                    "lat": round(float(item["latitude"]), 4),
                    "lon": round(float(item["longitude"]), 4),
                    "timezone": item.get("timezone"),
                    "source": "Open-Meteo Geocoding",
                }
            )
        if self.transport is None and formatted:
            if len(self._GEOCODE_CACHE) >= 256:
                oldest_key = min(self._GEOCODE_CACHE, key=lambda k: self._GEOCODE_CACHE[k][0])
                self._GEOCODE_CACHE.pop(oldest_key, None)
            self._GEOCODE_CACHE[cache_key] = (
                now + self._GEOCODE_TTL_SECONDS,
                [dict(item) for item in formatted],
            )
        return formatted

    async def _get_with_retry(
        self,
        url: str,
        params: dict,
        retries: int = 2,
        timeout_connect: float = 8.0,
        timeout_read: float = 10.0,
    ) -> Tuple[str, Optional[dict]]:
        timeout = httpx.Timeout(connect=timeout_connect, read=timeout_read, write=5.0, pool=5.0)
        async with httpx.AsyncClient(timeout=timeout, transport=self.transport) as client:
            for attempt in range(retries + 1):
                try:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 429:
                        retry_after_raw = resp.headers.get("retry-after")
                        retry_after: Optional[float] = None
                        if retry_after_raw:
                            try:
                                retry_after = float(retry_after_raw)
                            except ValueError:
                                retry_after = None
                        if retry_after is not None and retry_after > 5.0:
                            return ("rate_limited", None)
                        if attempt < retries:
                            if self.transport is None:
                                delay = min(1.5, max(0.4, retry_after or (0.45 * (attempt + 1))))
                                await asyncio.sleep(delay)
                            continue
                        return ("rate_limited", None)
                    if resp.status_code >= 500 and attempt < retries:
                        if self.transport is None:
                            await asyncio.sleep(0.15 * (attempt + 1))
                        continue
                    if resp.status_code >= 400:
                        return ("upstream_error", None)
                    return ("ok", resp.json())
                except httpx.HTTPError as exc:
                    if attempt == retries:
                        logger.warning("Open-Meteo request failed (%s): %s", url, exc.__class__.__name__)
                        return ("upstream_error", None)
                    if self.transport is None:
                        await asyncio.sleep(0.15 * (attempt + 1))
        return ("upstream_error", None)

    async def fetch_air_quality(self, lat: float, lon: float) -> Tuple[str, Optional[dict]]:
        """Fetch current and hourly modeled CAMS pollutants from Open-Meteo Air Quality."""
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "current": "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide",
            "hourly": "pm2_5,pm10,nitrogen_dioxide,ozone",
            "past_days": 7,
            "forecast_days": 1,
            "timezone": "GMT",
        }
        return await self._get_with_retry(self.aq_url, params)

    async def fetch_weather(self, lat: float, lon: float) -> Tuple[str, Optional[dict]]:
        """Fetch current weather and hourly outlook from Open-Meteo Forecast API."""
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation,weather_code,wind_speed_10m,wind_direction_10m"
            ),
            "hourly": (
                "temperature_2m,relative_humidity_2m,precipitation,"
                "wind_speed_10m,wind_direction_10m"
            ),
            "forecast_days": 2,
            "timezone": "GMT",
        }
        return await self._get_with_retry(self.weather_url, params)


def normalize_weather_payload(raw_weather: Optional[dict]) -> dict:
    """Transform raw Open-Meteo Forecast payload into structured WeatherSummary dict."""
    if not raw_weather or not raw_weather.get("current"):
        return {
            "temperature_c": None,
            "apparent_temperature_c": None,
            "humidity_pct": None,
            "wind_speed_kmh": None,
            "wind_direction_deg": None,
            "wind_compass": "—",
            "precipitation_mm": None,
            "weather_code": None,
            "weather_label": "Weather telemetry unavailable",
            "measured_at": None,
            "freshness_minutes": None,
            "source": "Open-Meteo Weather Forecast API (CC BY 4.0)",
            "is_available": False,
            "hourly_forecast": [],
        }

    now = datetime.now(timezone.utc)
    cur = raw_weather["current"]
    measured_dt = parse_openmeteo_utc(cur.get("time"))
    freshness = max(0, int((now - measured_dt).total_seconds() // 60)) if measured_dt else None
    wind_deg = _safe_float(cur.get("wind_direction_10m"))
    wmo_code = cur.get("weather_code")
    wmo_int = int(wmo_code) if wmo_code is not None else None

    hourly = raw_weather.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    hums = hourly.get("relative_humidity_2m") or []
    winds = hourly.get("wind_speed_10m") or []
    wdirs = hourly.get("wind_direction_10m") or []
    precips = hourly.get("precipitation") or []

    forecast_points: List[dict] = []
    ref_time = (measured_dt or now).replace(minute=0, second=0, microsecond=0)
    for idx, t_str in enumerate(times):
        ts = parse_openmeteo_utc(t_str)
        if ts is None or ts < ref_time:
            continue
        forecast_points.append(
            {
                "timestamp": ts,
                "temperature_c": _safe_float(temps[idx]) if idx < len(temps) else None,
                "humidity_pct": int(round(hums[idx])) if idx < len(hums) and hums[idx] is not None else None,
                "wind_speed_kmh": _safe_float(winds[idx]) if idx < len(winds) else None,
                "wind_direction_deg": _safe_float(wdirs[idx]) if idx < len(wdirs) else None,
                "precipitation_mm": _safe_float(precips[idx]) if idx < len(precips) else None,
            }
        )
        if len(forecast_points) >= 12:
            break

    return {
        "temperature_c": _safe_float(cur.get("temperature_2m")),
        "apparent_temperature_c": _safe_float(cur.get("apparent_temperature")),
        "humidity_pct": int(round(cur["relative_humidity_2m"])) if cur.get("relative_humidity_2m") is not None else None,
        "wind_speed_kmh": _safe_float(cur.get("wind_speed_10m")),
        "wind_direction_deg": wind_deg,
        "wind_compass": degrees_to_compass(wind_deg),
        "precipitation_mm": _safe_float(cur.get("precipitation")),
        "weather_code": wmo_int,
        "weather_label": WMO_WEATHER_LABELS.get(wmo_int, "Clear / Variable"),
        "measured_at": measured_dt,
        "freshness_minutes": freshness,
        "source": "Open-Meteo Weather Forecast API (CC BY 4.0)",
        "is_available": True,
        "hourly_forecast": forecast_points,
    }
