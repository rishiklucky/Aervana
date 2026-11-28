"""Deterministic transport emission calculator using DEFRA / US EPA factors."""

from typing import Dict, Tuple

# kg CO2e per passenger-kilometer (DEFRA / US EPA Passenger Transport Averages)
TRANSPORT_EMISSION_FACTORS: Dict[str, float] = {
    "petrol_car": 0.192,
    "diesel_car": 0.171,
    "carpool": 0.096,
    "electric_vehicle": 0.065,
    "metro_transit": 0.035,
    "bicycle_walk": 0.000,
}

TRANSPORT_LABELS: Dict[str, str] = {
    "petrol_car": "Petrol car",
    "diesel_car": "Diesel car",
    "carpool": "Carpooling (2+ occupants)",
    "electric_vehicle": "Electric vehicle",
    "metro_transit": "Public transport / Metro",
    "bicycle_walk": "Cycling or walking",
}


def compute_commute_savings(
    baseline_mode: str,
    alternative_mode: str,
    daily_distance_km: float,
    days_per_week: int,
) -> dict:
    """Compute deterministic daily, weekly, monthly, and annual CO2e avoided (kg)."""
    base_ef = TRANSPORT_EMISSION_FACTORS.get(baseline_mode, 0.192)
    alt_ef = TRANSPORT_EMISSION_FACTORS.get(alternative_mode, 0.035)
    dist = max(0.0, float(daily_distance_km))
    days = max(0, min(7, int(days_per_week)))

    daily_base = base_ef * dist
    daily_alt = alt_ef * dist
    daily_saved = max(0.0, daily_base - daily_alt)
    weekly_saved = daily_saved * days
    monthly_saved = weekly_saved * 4.33
    yearly_saved = weekly_saved * 52.0
    reduction_pct = round((daily_saved / daily_base) * 100) if daily_base > 0 else 0

    return {
        "baseline_mode": baseline_mode,
        "baseline_label": TRANSPORT_LABELS.get(baseline_mode, baseline_mode),
        "alternative_mode": alternative_mode,
        "alternative_label": TRANSPORT_LABELS.get(alternative_mode, alternative_mode),
        "baseline_factor": base_ef,
        "alternative_factor": alt_ef,
        "daily_saved_kg": round(daily_saved, 2),
        "weekly_saved_kg": round(weekly_saved, 1),
        "monthly_saved_kg": round(monthly_saved, 1),
        "yearly_saved_kg": round(yearly_saved, 1),
        "baseline_yearly_kg": round(daily_base * days * 52.0, 1),
        "alternative_yearly_kg": round(daily_alt * days * 52.0, 1),
        "reduction_pct": reduction_pct,
    }


def suggest_best_commute_alternative(current_mode: str, daily_distance_km: float) -> Tuple[str, str]:
    """Select practical lower-emission travel alternative for the user's trip length."""
    if current_mode in ("petrol_car", "diesel_car"):
        if daily_distance_km <= 6.0:
            return ("bicycle_walk", "cycling or walking")
        return ("metro_transit", "public transit / metro or carpooling")
    if current_mode == "carpool":
        return ("metro_transit", "public transit / metro")
    if current_mode == "electric_vehicle":
        return ("metro_transit", "public transit / metro on high-traffic days")
    return (current_mode, TRANSPORT_LABELS.get(current_mode, current_mode))
