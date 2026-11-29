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

METNO_WEATHER_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
NOMINATIM_GEOCODING_URL = "https://nominatim.openstreetmap.org/search"
BACKUP_USER_AGENT = "Aervana/1.0 (https://github.com/rishiklucky/Aervana)"

METNO_SYMBOL_LABELS = {
    "clearsky": "Clear sky",
    "fair": "Mainly clear",
    "partlycloudy": "Partly cloudy",
    "cloudy": "Overcast",
    "fog": "Fog / Winter mist",
    "lightrain": "Light rain",
    "rain": "Moderate rain",
    "heavyrain": "Heavy rain",
    "lightrainshowers": "Light rain showers",
    "rainshowers": "Moderate rain showers",
    "heavyrainshowers": "Heavy rain showers",
    "thunder": "Thunderstorm",
    "lightsnow": "Light snow",
    "snow": "Snow",
    "heavysnow": "Heavy snow",
    "sleet": "Sleet",
}


def _format_metno_symbol(symbol_code: Optional[str]) -> str:
    if not symbol_code:
        return "Clear / Variable"
    base = symbol_code.split("_", 1)[0].lower()
    for key, label in METNO_SYMBOL_LABELS.items():
        if key in base:
            return label
    return base.replace("_", " ").title()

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

    def __init__(
        self,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
        backup_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.aq_url = settings.openmeteo_air_quality_url
        self.weather_url = settings.openmeteo_forecast_url
        self.geocoding_url = settings.openmeteo_geocoding_url
        self.transport = transport
        self.backup_transport = backup_transport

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
        formatted: List[dict] = []
        if status_code == "ok" and payload is not None:
            for item in payload.get("results") or []:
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
        elif self.transport is None or self.backup_transport is not None:
            formatted = await self._search_nominatim(cleaned, bounded_limit)
        else:
            raise RuntimeError(f"Open-Meteo geocoding unavailable ({status_code})")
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

    async def _search_nominatim(self, query: str, limit: int) -> List[dict]:
        """Fallback geocoder via OpenStreetMap Nominatim when Open-Meteo is rate-limited."""
        timeout = httpx.Timeout(connect=4.0, read=8.0, write=4.0, pool=4.0)
        transport = self.backup_transport if self.backup_transport is not None else self.transport
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
                resp = await client.get(
                    NOMINATIM_GEOCODING_URL,
                    params={"q": query, "format": "json", "addressdetails": 1, "limit": limit},
                    headers={"User-Agent": BACKUP_USER_AGENT},
                )
                resp.raise_for_status()
                items = resp.json() or []
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Nominatim backup geocoding failed: %s", exc.__class__.__name__)
            raise RuntimeError("Geocoding fallback unavailable") from exc

        formatted: List[dict] = []
        for item in items:
            addr = item.get("address") or {}
            city = (
                addr.get("city")
                or addr.get("town")
                or addr.get("village")
                or addr.get("municipality")
                or (item.get("display_name") or query).split(",")[0].strip()
            )
            admin = addr.get("state") or addr.get("state_district") or ""
            country = addr.get("country") or "Global"
            display_parts = [city]
            if admin and admin.lower() != city.lower():
                display_parts.append(admin)
            formatted.append(
                {
                    "name": " · ".join(display_parts),
                    "city": city,
                    "zone": admin or city,
                    "country": country,
                    "lat": round(float(item["lat"]), 4),
                    "lon": round(float(item["lon"]), 4),
                    "timezone": None,
                    "source": "OpenStreetMap Nominatim",
                }
            )
        return formatted

    async def fetch_metno_weather(self, lat: float, lon: float) -> Optional[dict]:
        """Fallback weather lookup via MET Norway Locationforecast 2.0 (zero API key required)."""
        timeout = httpx.Timeout(connect=5.0, read=8.0, write=4.0, pool=4.0)
        transport = self.backup_transport if self.backup_transport is not None else self.transport
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
                resp = await client.get(
                    METNO_WEATHER_URL,
                    params={"lat": round(lat, 4), "lon": round(lon, 4)},
                    headers={"User-Agent": BACKUP_USER_AGENT},
                )
                if resp.status_code != 200:
                    logger.warning("MET Norway fallback returned HTTP %s", resp.status_code)
                    return None
                return resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("MET Norway fallback failed: %s", exc.__class__.__name__)
            return None

    async def fetch_weather_with_fallback(self, lat: float, lon: float) -> Tuple[str, dict]:
        """Fetch Open-Meteo weather and seamlessly fall back to MET Norway on rate limits."""
        om_status, raw_om = await self.fetch_weather(lat, lon)
        if om_status == "ok" and raw_om:
            parsed = normalize_weather_payload(raw_om)
            if parsed.get("is_available"):
                return (om_status, parsed)

        if self.transport is None or self.backup_transport is not None:
            raw_metno = await self.fetch_metno_weather(lat, lon)
            metno_parsed = normalize_metno_payload(raw_metno)
            if metno_parsed.get("is_available"):
                return (om_status, metno_parsed)

        return (om_status, normalize_weather_payload(None))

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


def normalize_metno_payload(raw_metno: Optional[dict]) -> dict:
    """Transform MET Norway Locationforecast 2.0 response into WeatherSummary dict."""
    series = ((raw_metno or {}).get("properties") or {}).get("timeseries") or []
    if not series:
        return normalize_weather_payload(None)

    now = datetime.now(timezone.utc)
    first = series[0]
    measured_dt = parse_openmeteo_utc(first.get("time"))
    freshness = max(0, int((now - measured_dt).total_seconds() // 60)) if measured_dt else None
    data = first.get("data") or {}
    instant = data.get("instant", {}).get("details") or {}
    next_1h = data.get("next_1_hours") or data.get("next_6_hours") or {}
    symbol = (next_1h.get("summary") or {}).get("symbol_code")
    precip = _safe_float((next_1h.get("details") or {}).get("precipitation_amount"))
    wind_ms = _safe_float(instant.get("wind_speed"))
    wind_kmh = round(wind_ms * 3.6, 1) if wind_ms is not None else None
    wind_deg = _safe_float(instant.get("wind_from_direction"))
    hum = _safe_float(instant.get("relative_humidity"))

    forecast_points: List[dict] = []
    for entry in series[1:13]:
        ts = parse_openmeteo_utc(entry.get("time"))
        if ts is None:
            continue
        ed = entry.get("data") or {}
        inst = ed.get("instant", {}).get("details") or {}
        n1 = ed.get("next_1_hours") or ed.get("next_6_hours") or {}
        w_ms = _safe_float(inst.get("wind_speed"))
        h_val = _safe_float(inst.get("relative_humidity"))
        forecast_points.append(
            {
                "timestamp": ts,
                "temperature_c": _safe_float(inst.get("air_temperature")),
                "humidity_pct": int(round(h_val)) if h_val is not None else None,
                "wind_speed_kmh": round(w_ms * 3.6, 1) if w_ms is not None else None,
                "wind_direction_deg": _safe_float(inst.get("wind_from_direction")),
                "precipitation_mm": _safe_float((n1.get("details") or {}).get("precipitation_amount")),
            }
        )

    return {
        "temperature_c": _safe_float(instant.get("air_temperature")),
        "apparent_temperature_c": None,
        "humidity_pct": int(round(hum)) if hum is not None else None,
        "wind_speed_kmh": wind_kmh,
        "wind_direction_deg": wind_deg,
        "wind_compass": degrees_to_compass(wind_deg),
        "precipitation_mm": precip if precip is not None else 0.0,
        "weather_code": None,
        "weather_label": _format_metno_symbol(symbol),
        "measured_at": measured_dt,
        "freshness_minutes": freshness,
        "source": "MET Norway Locationforecast 2.0 (CC BY 4.0)",
        "is_available": True,
        "hourly_forecast": forecast_points,
    }
