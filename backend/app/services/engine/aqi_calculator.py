"""Deterministic US EPA AQI calculator (40 CFR Part 58 Appendix G, 2024 PM2.5 update)."""

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class AqiCategory:
    tier: int
    label: str
    severity: str
    guidance: str


CATEGORIES: Tuple[Tuple[int, int, AqiCategory], ...] = (
    (
        0,
        50,
        AqiCategory(
            tier=0,
            label="Good",
            severity="good",
            guidance="Air quality is satisfactory with minimal risk for outdoor routines.",
        ),
    ),
    (
        51,
        100,
        AqiCategory(
            tier=1,
            label="Moderate",
            severity="moderate",
            guidance="Acceptable air quality; unusually sensitive individuals should monitor symptoms.",
        ),
    ),
    (
        101,
        150,
        AqiCategory(
            tier=2,
            label="Unhealthy for Sensitive Groups",
            severity="sensitive",
            guidance="Children, older adults, and sensitive groups should limit prolonged outdoor exertion.",
        ),
    ),
    (
        151,
        200,
        AqiCategory(
            tier=3,
            label="Unhealthy",
            severity="unhealthy",
            guidance="Everyone may begin to experience effects; shift vigorous exercise indoors.",
        ),
    ),
    (
        201,
        300,
        AqiCategory(
            tier=4,
            label="Very Unhealthy",
            severity="unhealthy",
            guidance="Health alert: avoid prolonged outdoor activity and keep indoor air filtered.",
        ),
    ),
    (
        301,
        500,
        AqiCategory(
            tier=5,
            label="Hazardous",
            severity="unhealthy",
            guidance="Emergency conditions: remain indoors with sealed drafts and continuous filtration.",
        ),
    ),
)

# US EPA AQI Breakpoints: (BP_Lo, BP_Hi, I_Lo, I_Hi)
# PM2.5 (µg/m³, 2024 US EPA revised breakpoints)
# PM10 (µg/m³)
# O3 (ppb, 8-hour breakpoints)
# CO (ppm, 8-hour breakpoints)
# SO2 (ppb, 1-hour breakpoints)
# NO2 (ppb, 1-hour breakpoints)
EPA_BREAKPOINTS: Dict[str, Tuple[Tuple[float, float, int, int], ...]] = {
    "pm25": (
        (0.0, 9.0, 0, 50),
        (9.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 125.4, 151, 200),
        (125.5, 225.4, 201, 300),
        (225.5, 325.4, 301, 500),
    ),
    "pm10": (
        (0.0, 54.0, 0, 50),
        (55.0, 154.0, 51, 100),
        (155.0, 254.0, 101, 150),
        (255.0, 354.0, 151, 200),
        (355.0, 424.0, 201, 300),
        (425.0, 604.0, 301, 500),
    ),
    "o3": (
        (0.0, 54.0, 0, 50),
        (55.0, 70.0, 51, 100),
        (71.0, 85.0, 101, 150),
        (86.0, 105.0, 151, 200),
        (106.0, 200.0, 201, 300),
    ),
    "co": (
        (0.0, 4.4, 0, 50),
        (4.5, 9.4, 51, 100),
        (9.5, 12.4, 101, 150),
        (12.5, 15.4, 151, 200),
        (15.5, 30.4, 201, 300),
        (30.5, 50.4, 301, 500),
    ),
    "so2": (
        (0.0, 35.0, 0, 50),
        (36.0, 75.0, 51, 100),
        (76.0, 185.0, 101, 150),
        (186.0, 304.0, 151, 200),
        (305.0, 604.0, 201, 300),
        (605.0, 1004.0, 301, 500),
    ),
    "no2": (
        (0.0, 53.0, 0, 50),
        (54.0, 100.0, 51, 100),
        (101.0, 360.0, 101, 150),
        (361.0, 649.0, 151, 200),
        (650.0, 1249.0, 201, 300),
        (1250.0, 2049.0, 301, 500),
    ),
}

POLLUTANT_TRUNCATION_DECIMALS: Dict[str, int] = {
    "pm25": 1,
    "pm10": 0,
    "o3": 0,
    "co": 1,
    "so2": 0,
    "no2": 0,
}

# Conversion factors at 25°C, 1 atm (101.325 kPa):
# µg/m³ -> ppb = µg/m³ * 24.45 / MW
# MW: O3=48.00 (1.963 µg/m³/ppb), NO2=46.01 (1.882), SO2=64.07 (2.620), CO=28.01 (1.145 mg/m³/ppm)
MOLECULAR_MASS_CONVERSION = {
    "o3": 1.963,
    "no2": 1.882,
    "so2": 2.620,
    "co_mg_per_ppm": 1.145,
}


def normalize_unit_string(unit: str) -> str:
    """Normalize Unicode unit variations for consistent validation."""
    cleaned = (unit or "").strip().lower()
    cleaned = cleaned.replace("μ", "u").replace("µ", "u").replace("³", "3")
    return cleaned


def convert_to_epa_target_unit(
    pollutant: str,
    value: Optional[float],
    unit: str,
) -> Optional[float]:
    """Validate pollutant measurement and convert to the US EPA breakpoint unit.

    Returns None when value is missing, negative, non-finite, or unit is unsupported.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(numeric) or math.isinf(numeric) or numeric < 0:
        return None

    norm_unit = normalize_unit_string(unit)
    p = pollutant.lower()

    if p in ("pm25", "pm10"):
        if norm_unit in ("ug/m3", "ug/m^3", "mcg/m3"):
            return numeric
        if norm_unit in ("mg/m3", "mg/m^3"):
            return numeric * 1000.0
        return None

    if p in ("o3", "no2", "so2"):
        if norm_unit == "ppb":
            return numeric
        if norm_unit == "ppm":
            return numeric * 1000.0
        if norm_unit in ("ug/m3", "ug/m^3", "mcg/m3"):
            factor = MOLECULAR_MASS_CONVERSION[p]
            return numeric / factor
        return None

    if p == "co":
        if norm_unit == "ppm":
            return numeric
        if norm_unit == "ppb":
            return numeric / 1000.0
        if norm_unit in ("mg/m3", "mg/m^3"):
            return numeric / MOLECULAR_MASS_CONVERSION["co_mg_per_ppm"]
        if norm_unit in ("ug/m3", "ug/m^3", "mcg/m3"):
            return (numeric / 1000.0) / MOLECULAR_MASS_CONVERSION["co_mg_per_ppm"]
        return None

    return None


def _truncate(value: float, decimals: int) -> float:
    factor = 10 ** decimals
    return math.floor(value * factor + 1e-9) / factor


def compute_sub_index(pollutant: str, value: Optional[float], unit: str) -> Optional[int]:
    """Compute US EPA AQI sub-index for a single pollutant using linear interpolation."""
    p = pollutant.lower()
    if p not in EPA_BREAKPOINTS:
        return None

    target_value = convert_to_epa_target_unit(p, value, unit)
    if target_value is None:
        return None

    truncated = _truncate(target_value, POLLUTANT_TRUNCATION_DECIMALS[p])
    breakpoints = EPA_BREAKPOINTS[p]

    for bp_lo, bp_hi, i_lo, i_hi in breakpoints:
        if truncated <= bp_hi:
            clamped = max(bp_lo, truncated)
            if bp_hi == bp_lo:
                return i_lo
            aqi = ((i_hi - i_lo) / (bp_hi - bp_lo)) * (clamped - bp_lo) + i_lo
            return int(round(aqi))

    # Above highest EPA table breakpoint
    return 500


def classify_aqi(aqi_value: Optional[int]) -> AqiCategory:
    """Map numeric AQI (0-500) to US EPA category metadata."""
    if aqi_value is None:
        return AqiCategory(
            tier=-1,
            label="Unavailable",
            severity="info",
            guidance="Insufficient valid pollutant measurements to calculate US EPA AQI.",
        )
    clamped = max(0, min(500, int(aqi_value)))
    for low, high, cat in CATEGORIES:
        if low <= clamped <= high:
            return cat
    return CATEGORIES[-1][2]


def calculate_overall_aqi(readings: Dict[str, Tuple[Optional[float], str]]) -> dict:
    """Calculate overall US EPA AQI and per-pollutant sub-indices from concentration inputs."""
    sub_indices: Dict[str, int] = {}
    for pollutant, (val, unit) in readings.items():
        sub = compute_sub_index(pollutant, val, unit)
        if sub is not None:
            sub_indices[pollutant] = sub

    if not sub_indices:
        cat = classify_aqi(None)
        return {
            "value": None,
            "category": cat.label,
            "severity": cat.severity,
            "tier": cat.tier,
            "guidance": cat.guidance,
            "dominant_pollutant": None,
            "sub_indices": {},
            "standard": "US EPA AQI (40 CFR Part 58 Appendix G, 2024 PM2.5)",
        }

    dominant_pollutant = max(sub_indices, key=lambda k: sub_indices[k])
    overall_value = sub_indices[dominant_pollutant]
    cat = classify_aqi(overall_value)

    return {
        "value": overall_value,
        "category": cat.label,
        "severity": cat.severity,
        "tier": cat.tier,
        "guidance": cat.guidance,
        "dominant_pollutant": dominant_pollutant,
        "sub_indices": sub_indices,
        "standard": "US EPA AQI (40 CFR Part 58 Appendix G, 2024 PM2.5)",
    }
