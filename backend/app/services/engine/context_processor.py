"""User context processor unifying location, family, routine, habits, preferences & history."""

from dataclasses import dataclass, field
from typing import Any, Dict, List

from app.services.engine.env_validator import ValidatedEnvironmentContext

AGE_LABELS = {
    "infants_toddlers": "Infants/Toddlers",
    "children": "Children",
    "adults": "Adults",
    "older_adults": "Older Adults (65+)",
    "sensitive_respiratory": "Respiratory Sensitivity",
}


@dataclass(frozen=True)
class ProcessedUserContext:
    location_name: str
    city: str
    family_size: int
    age_groups: List[str]
    has_children: bool
    has_older_adults: bool
    has_respiratory_sensitivity: bool
    has_sensitive_members: bool
    home_type: str
    work_study_routine: str
    is_wfh: bool
    transport_mode: str
    commute_distance_km: float
    commute_days_per_week: int
    commute_time_window: str
    is_long_commuter: bool
    outdoor_habits: List[str]
    has_frequent_outdoor_habits: bool
    has_purifier: bool
    purifier_count: int
    has_kitchen_exhaust: bool
    sustainability_preferences: List[str]
    temperature_unit: str
    aqi_alert_threshold: int
    notifications_enabled: bool
    privacy_minimal_mode: bool
    previous_completed_rules: List[str] = field(default_factory=list)
    previous_skipped_rules: List[str] = field(default_factory=list)
    context_highlights: List[str] = field(default_factory=list)


def build_decision_context(
    user: Dict[str, Any],
    family_profile: Dict[str, Any],
    preferences: Dict[str, Any],
    env_ctx: ValidatedEnvironmentContext,
    previous_actions: Dict[str, List[str]] | None = None,
) -> ProcessedUserContext:
    """Combine all 10 user & environmental dimensions into a deterministic context."""
    active_loc = user.get("active_location") or family_profile.get("location") or {}
    location_name = str(active_loc.get("name") or "Selected Zone")
    city = str(active_loc.get("city") or location_name)

    family_size = max(1, int(family_profile.get("family_size") or 1))
    age_groups = list(family_profile.get("age_groups") or [])
    has_children = "infants_toddlers" in age_groups or "children" in age_groups
    has_older_adults = "older_adults" in age_groups
    has_resp = "sensitive_respiratory" in age_groups
    has_sensitive = has_children or has_older_adults or has_resp

    routine = str(family_profile.get("work_study_routine") or "hybrid")
    is_wfh = routine in ("remote", "home_based")

    commute = family_profile.get("daily_commute") or {}
    commute_distance_km = float(commute.get("distance_km") or 0.0)
    commute_days = int(commute.get("days_per_week") or 0)
    commute_window = str(commute.get("time_window") or "morning_peak")
    transport_mode = str(family_profile.get("transportation_preference") or "metro_transit")
    is_long_commuter = (not is_wfh) and commute_distance_km >= 15.0 and commute_days >= 3

    outdoor_habits = list(family_profile.get("outdoor_activity_habits") or [])
    has_frequent_outdoor = any(
        h in outdoor_habits
        for h in ("morning_walk", "evening_walk", "outdoor_fitness", "children_outdoor_play")
    )

    purifier_info = family_profile.get("indoor_air_purifier") or {}
    has_purifier = bool(purifier_info.get("available", False))
    purifier_count = int(purifier_info.get("purifier_count") or 0) if has_purifier else 0
    has_kitchen_exhaust = bool(purifier_info.get("has_kitchen_exhaust", True))

    sustain_prefs = list(family_profile.get("sustainability_preferences") or [])
    temp_unit = str(preferences.get("temperature_unit") or "celsius")
    alert_threshold = int(preferences.get("aqi_alert_threshold") or 101)
    notifications_enabled = bool(preferences.get("notifications_enabled", True))
    privacy_minimal = bool(preferences.get("privacy_minimal_mode", True))

    prev_completed = list((previous_actions or {}).get("completed") or [])
    prev_skipped = list((previous_actions or {}).get("skipped") or [])

    highlights = [
        f"Location: {location_name}",
        f"Household: {family_size} member(s)"
        + (f" ({', '.join(AGE_LABELS.get(g, g) for g in age_groups)})" if age_groups else ""),
        f"Routine: {'Work/Study from home' if is_wfh else routine.replace('_', ' ').title()}",
        f"Indoor filtration: {'HEPA available (' + str(max(1, purifier_count)) + ')' if has_purifier else 'No HEPA purifier'}",
    ]
    if not is_wfh and commute_distance_km > 0:
        highlights.append(
            f"Commute: {commute_distance_km:.0f} km/day · {transport_mode.replace('_', ' ')}"
        )
    if env_ctx.aqi_value is not None:
        highlights.append(f"AQI: {env_ctx.aqi_value} ({env_ctx.aqi_category})")
    else:
        highlights.append("Environmental feed: Limited / Unavailable")

    return ProcessedUserContext(
        location_name=location_name,
        city=city,
        family_size=family_size,
        age_groups=age_groups,
        has_children=has_children,
        has_older_adults=has_older_adults,
        has_respiratory_sensitivity=has_resp,
        has_sensitive_members=has_sensitive,
        home_type=str(family_profile.get("home_type") or "apartment"),
        work_study_routine=routine,
        is_wfh=is_wfh,
        transport_mode=transport_mode,
        commute_distance_km=commute_distance_km,
        commute_days_per_week=commute_days,
        commute_time_window=commute_window,
        is_long_commuter=is_long_commuter,
        outdoor_habits=outdoor_habits,
        has_frequent_outdoor_habits=has_frequent_outdoor,
        has_purifier=has_purifier,
        purifier_count=purifier_count,
        has_kitchen_exhaust=has_kitchen_exhaust,
        sustainability_preferences=sustain_prefs,
        temperature_unit=temp_unit,
        aqi_alert_threshold=alert_threshold,
        notifications_enabled=notifications_enabled,
        privacy_minimal_mode=privacy_minimal,
        previous_completed_rules=prev_completed,
        previous_skipped_rules=prev_skipped,
        context_highlights=highlights,
    )


def build_anonymized_prompt_context(
    ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
) -> dict:
    """Build strictly PII-free context dictionary safe to transmit to Gemini."""
    return {
        "zone": ctx.location_name,
        "household_size": ctx.family_size,
        "age_groups": [AGE_LABELS.get(g, g) for g in ctx.age_groups],
        "home_type": ctx.home_type,
        "work_study_routine": ctx.work_study_routine,
        "has_hepa_purifier": ctx.has_purifier,
        "has_kitchen_exhaust": ctx.has_kitchen_exhaust,
        "commute_mode": ctx.transport_mode,
        "commute_distance_km": ctx.commute_distance_km,
        "outdoor_habits": ctx.outdoor_habits,
        "sustainability_preferences": ctx.sustainability_preferences,
        "data_quality": env_ctx.data_quality,
        "freshness_label": env_ctx.freshness.label,
        "aqi_value": env_ctx.aqi_value,
        "aqi_category": env_ctx.aqi_category,
        "dominant_pollutant": env_ctx.dominant_pollutant,
        "pm25_ugm3": env_ctx.pm25_ugm3,
        "temperature_c": env_ctx.temperature_c,
        "humidity_pct": env_ctx.humidity_pct,
        "wind_speed_kmh": env_ctx.wind_speed_kmh,
        "wind_compass": env_ctx.wind_compass,
        "precipitation_mm": env_ctx.precipitation_mm,
        "stagnation_risk": env_ctx.stagnation_risk,
        "best_window_label": env_ctx.best_window_label,
    }
