"""Deterministic transport, electricity & lifestyle emission engine using documented factors."""

from typing import Any, Dict, List, Optional, Tuple

# Base passenger transport emission factors (kg CO2e per passenger-km, single occupancy baseline)
# Sources: UK DESNZ / DEFRA GHG Conversion Factors & US EPA Emission Factors Hub
TRANSPORT_EMISSION_FACTORS: Dict[str, float] = {
    "petrol_car": 0.192,
    "diesel_car": 0.171,
    "carpool": 0.096,
    "electric_vehicle": 0.065,
    "metro_transit": 0.035,
    "cycling": 0.000,
    "walking": 0.000,
    "bicycle_walk": 0.000,
}

TRANSPORT_LABELS: Dict[str, str] = {
    "petrol_car": "Petrol vehicle",
    "diesel_car": "Diesel vehicle",
    "carpool": "Carpooling",
    "electric_vehicle": "Electric vehicle",
    "metro_transit": "Public transportation",
    "cycling": "Cycling",
    "walking": "Walking",
    "bicycle_walk": "Cycling or walking",
}

VEHICLE_SIZE_MULTIPLIERS: Dict[str, float] = {
    "compact": 0.85,
    "standard": 1.00,
    "large_suv": 1.25,
}

# EV assumption: 0.15 kWh/km average efficiency * grid carbon intensity (kg CO2e/kWh)
# Sources: IEA Electricity Emission Factors & US EPA eGRID profiles
EV_KWH_PER_KM: float = 0.15
GRID_INTENSITY_FACTORS: Dict[str, Tuple[float, str]] = {
    "renewables_heavy": (0.10, "Renewables-heavy grid (0.10 kg CO2e/kWh)"),
    "mixed_average": (0.433, "Mixed utility grid average (0.433 kg CO2e/kWh)"),
    "coal_heavy": (0.71, "Coal-heavy grid (0.71 kg CO2e/kWh)"),
}

# Conservative high-footprint -> plant-forward meal swap differential (kg CO2e per swapped meal)
# Source: Poore & Nemecek (2018, Science) / UN FAO conservative dietary differential
PLANT_MEAL_SWAP_KG_CO2E: float = 2.5

SIMULATOR_MODES_ORDER: List[str] = [
    "petrol_car",
    "diesel_car",
    "carpool",
    "electric_vehicle",
    "metro_transit",
    "cycling",
    "walking",
]


def resolve_effective_transport_factor(
    mode: str,
    *,
    passengers: int = 1,
    vehicle_size: str = "standard",
    grid_profile: str = "mixed_average",
) -> float:
    """Compute effective kg CO2e / passenger-km incorporating occupancy, size & grid mix."""
    pax = max(1, min(6, int(passengers)))
    size_mult = VEHICLE_SIZE_MULTIPLIERS.get(vehicle_size, 1.00)

    if mode in ("cycling", "walking", "bicycle_walk"):
        return 0.0
    if mode == "metro_transit":
        return TRANSPORT_EMISSION_FACTORS["metro_transit"]
    if mode == "electric_vehicle":
        grid_kg, _ = GRID_INTENSITY_FACTORS.get(grid_profile, GRID_INTENSITY_FACTORS["mixed_average"])
        vehicle_ef = EV_KWH_PER_KM * grid_kg * size_mult
        return round(vehicle_ef / pax, 4)
    if mode == "carpool":
        effective_pax = max(2, pax)
        vehicle_ef = TRANSPORT_EMISSION_FACTORS["petrol_car"] * size_mult
        return round(vehicle_ef / effective_pax, 4)

    base_ef = TRANSPORT_EMISSION_FACTORS.get(mode, TRANSPORT_EMISSION_FACTORS["petrol_car"])
    return round((base_ef * size_mult) / pax, 4)


def compute_commute_savings(
    baseline_mode: str,
    alternative_mode: str,
    daily_distance_km: float,
    days_per_week: int,
) -> dict:
    """Backwards-compatible helper for decision engine & AI commute savings checks."""
    base_ef = resolve_effective_transport_factor(baseline_mode, passengers=1)
    alt_pax = 2 if alternative_mode == "carpool" else 1
    alt_ef = resolve_effective_transport_factor(alternative_mode, passengers=alt_pax)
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


def calculate_lifestyle_impact(
    *,
    baseline_mode: str,
    alternative_mode: str,
    trip_distance_km: float,
    trips_per_week: int,
    baseline_passengers: int = 1,
    alternative_passengers: Optional[int] = None,
    vehicle_size: str = "standard",
    grid_profile: str = "mixed_average",
    electricity_kwh_saved_weekly: float = 0.0,
    plant_forward_meals_weekly: int = 0,
) -> Dict[str, Any]:
    """Compute complete multi-horizon deterministic commute, electricity & lifestyle impacts."""
    resolved_alt_pax = (
        max(2, alternative_passengers)
        if alternative_mode == "carpool" and alternative_passengers is not None
        else (2 if alternative_mode == "carpool" else (alternative_passengers or 1))
    )

    base_ef = resolve_effective_transport_factor(
        baseline_mode,
        passengers=baseline_passengers,
        vehicle_size=vehicle_size,
        grid_profile=grid_profile,
    )
    alt_ef = resolve_effective_transport_factor(
        alternative_mode,
        passengers=resolved_alt_pax,
        vehicle_size=vehicle_size,
        grid_profile=grid_profile,
    )

    weekly_km = round(trip_distance_km * trips_per_week, 2)
    per_trip_base = base_ef * trip_distance_km
    per_trip_alt = alt_ef * trip_distance_km

    weekly_commute_base = base_ef * weekly_km
    weekly_commute_alt = alt_ef * weekly_km
    commute_weekly_saved = max(0.0, weekly_commute_base - weekly_commute_alt)

    grid_kg_per_kwh, grid_label = GRID_INTENSITY_FACTORS.get(
        grid_profile, GRID_INTENSITY_FACTORS["mixed_average"]
    )
    elec_weekly_saved = max(0.0, float(electricity_kwh_saved_weekly)) * grid_kg_per_kwh
    lifestyle_weekly_saved = max(0, int(plant_forward_meals_weekly)) * PLANT_MEAL_SWAP_KG_CO2E

    total_weekly_saved = commute_weekly_saved + elec_weekly_saved + lifestyle_weekly_saved
    total_monthly_saved = total_weekly_saved * 4.33
    total_yearly_saved = total_weekly_saved * 52.0

    reduction_pct = (
        round((commute_weekly_saved / weekly_commute_base) * 100)
        if weekly_commute_base > 0
        else 0
    )

    mode_comparisons: List[Dict[str, Any]] = []
    for mode_key in SIMULATOR_MODES_ORDER:
        pax = 2 if mode_key == "carpool" else 1
        ef = resolve_effective_transport_factor(
            mode_key,
            passengers=pax,
            vehicle_size=vehicle_size,
            grid_profile=grid_profile,
        )
        mode_weekly = ef * weekly_km
        mode_comparisons.append(
            {
                "mode": mode_key,
                "label": TRANSPORT_LABELS[mode_key],
                "effective_factor_kg_per_km": round(ef, 4),
                "weekly_co2_kg": round(mode_weekly, 2),
                "yearly_co2_kg": round(mode_weekly * 52.0, 1),
            }
        )

    assumptions = [
        {
            "name": "Baseline transport factor",
            "value": f"{base_ef:.3f}",
            "unit": "kg CO2e/p-km",
            "source": "UK DESNZ / DEFRA & US EPA Emission Factors Hub",
            "notes": f"{TRANSPORT_LABELS.get(baseline_mode, baseline_mode)} ({vehicle_size}, {baseline_passengers} pax)",
        },
        {
            "name": "Alternative transport factor",
            "value": f"{alt_ef:.3f}",
            "unit": "kg CO2e/p-km",
            "source": "UK DESNZ / DEFRA & US EPA Emission Factors Hub",
            "notes": f"{TRANSPORT_LABELS.get(alternative_mode, alternative_mode)} ({resolved_alt_pax} pax)",
        },
        {
            "name": "Electricity & EV grid intensity",
            "value": f"{grid_kg_per_kwh:.3f}",
            "unit": "kg CO2e/kWh",
            "source": "IEA Electricity Emission Factors / EPA eGRID",
            "notes": f"{grid_label}; EV assumed at {EV_KWH_PER_KM} kWh/km",
        },
        {
            "name": "Plant-forward meal swap differential",
            "value": f"{PLANT_MEAL_SWAP_KG_CO2E:.1f}",
            "unit": "kg CO2e/meal",
            "source": "Poore & Nemecek (2018) / UN FAO conservative average",
            "notes": "Applied only to user-selected plant-forward meal swaps/week",
        },
    ]

    scientific_boundaries = {
        "carbon_emissions": (
            f"Estimated {round(total_weekly_saved, 2)} kg CO2e/week avoided "
            f"({round(total_yearly_saved, 1)} kg CO2e/year) across transport, home electricity, and dietary choices."
        ),
        "local_pollutants": (
            "Shifting fossil-fuel car trips to electric transit, cycling, or walking eliminates direct tailpipe "
            "NOx and exhaust PM2.5 along travel corridors (minor non-exhaust brake/tyre wear still applies to vehicles)."
        ),
        "personal_exposure": (
            "Inhaled pollution depends on route and cabin ventilation: using car air recirculation trims cabin NO2 peaks, "
            "while cyclists/walkers reduce personal dose by riding parallel green streets away from idling traffic."
        ),
        "ambient_aqi": (
            "Scientific boundary: individual household changes lower personal carbon footprint and local corridor exhaust, "
            "but do not directly change neighborhood ambient AQI station readings in isolation."
        ),
    }

    return {
        "baseline_factor": base_ef,
        "alternative_factor": alt_ef,
        "weekly_distance_km": weekly_km,
        "commute_per_trip_base_kg": round(per_trip_base, 2),
        "commute_per_trip_alt_kg": round(per_trip_alt, 2),
        "baseline_weekly_total_kg": round(weekly_commute_base, 2),
        "alternative_weekly_total_kg": round(weekly_commute_alt, 2),
        "commute_weekly_saved_kg": round(commute_weekly_saved, 2),
        "electricity_weekly_saved_kg": round(elec_weekly_saved, 2),
        "lifestyle_weekly_saved_kg": round(lifestyle_weekly_saved, 2),
        "total_weekly_saved_kg": round(total_weekly_saved, 2),
        "total_monthly_saved_kg": round(total_monthly_saved, 1),
        "total_yearly_saved_kg": round(total_yearly_saved, 1),
        "reduction_pct": reduction_pct,
        "mode_comparisons": mode_comparisons,
        "assumptions": assumptions,
        "scientific_boundaries": scientific_boundaries,
    }
