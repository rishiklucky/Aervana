"""Geospatial helpers: grid normalization, Haversine distance, and compass bearings."""

import math


def make_grid_key(lat: float, lon: float) -> str:
    """Round coordinates to 2 decimal places (~1.1 km) for shared cache keys."""
    return f"{round(lat, 2):.2f}_{round(lon, 2):.2f}"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two WGS84 coordinates in kilometers."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(earth_radius_km * c, 2)


def degrees_to_compass(degrees: float | None) -> str:
    """Convert meteorological wind bearing (0-360 deg) to 8-point compass direction."""
    if degrees is None or math.isnan(degrees):
        return "—"
    directions = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = round((degrees % 360.0) / 45.0) % 8
    return directions[idx]
