"""Rule-based, context-aware environmental decision engine."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.models.action_plan import (
    ActionPlanResponse,
    ActivityGroup,
    CompletionSummary,
    PriorityLevel,
    RecommendationCategory,
    RecommendationItem,
    TimeSlot,
)
from app.models.environment import EnvironmentalSnapshotResponse
from app.services.engine.context_processor import ProcessedUserContext, build_decision_context
from app.services.engine.emissions import (
    TRANSPORT_LABELS,
    compute_commute_savings,
    suggest_best_commute_alternative,
)
from app.services.engine.env_validator import (
    ValidatedEnvironmentContext,
    evaluate_environmental_context,
)


@dataclass
class _CandidateRule:
    rule_id: str
    title: str
    category: RecommendationCategory
    time_slot: TimeSlot
    activity_group: ActivityGroup
    base_score: int
    description: str
    reasoning: str
    instructions: List[str]
    expected_benefit: str
    relevant_context: List[str]
    estimated_minutes: int = 10
    estimated_co2_saved_kg: float = 0.0
    safety_critical: bool = False


def _format_temp(temp_c: Optional[float], unit: str) -> str:
    if temp_c is None:
        return "temperature unavailable"
    if unit == "fahrenheit":
        return f"{round((temp_c * 9 / 5) + 32, 1)}°F"
    return f"{round(temp_c, 1)}°C"


def _score_to_priority(score: int) -> PriorityLevel:
    if score >= 78:
        return "high"
    if score >= 52:
        return "medium"
    return "low"


def compute_completion_summary(items: List[RecommendationItem]) -> CompletionSummary:
    """Compute completion metrics for an action list."""
    total = len(items)
    completed = sum(1 for item in items if item.status == "completed")
    skipped = sum(1 for item in items if item.status == "skipped")
    pending = max(0, total - completed - skipped)
    rate = round((completed / total) * 100) if total > 0 else 0
    return CompletionSummary(
        total=total,
        completed=completed,
        skipped=skipped,
        pending=pending,
        completion_rate_pct=rate,
    )


def _evaluate_data_status_candidates(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Handle missing or stale environmental telemetry conservatively without inventing figures."""
    candidates: List[_CandidateRule] = []
    if env.data_quality == "missing":
        candidates.append(
            _CandidateRule(
                rule_id="data_missing_conservative_guard",
                title="Use conservative exposure precautions until live data resumes",
                category="pollution_daily_routine",
                time_slot="morning",
                activity_group="indoor",
                base_score=88,
                safety_critical=True,
                description=(
                    f"Live pollutant measurements for {ctx.location_name} are currently unavailable. "
                    "Avoid heavy outdoor exertion until fresh readings confirm safe dispersion."
                ),
                reasoning=(
                    "Missing station and modeled readings prevent verifying real-time PM2.5 or ozone risk, "
                    "so Aervana applies conservative health-first precautions without guessing pollutant numbers."
                ),
                instructions=[
                    "Check local haze/visibility before prolonged outdoor exercise or children's play.",
                    "Keep kitchen exhaust running while cooking and avoid burning incense or candles indoors.",
                    "Tap 'Refresh Plan' later to re-evaluate once telemetry reconnects.",
                ],
                expected_benefit="Prevents unmonitored exposure spikes while telemetry feeds recover.",
                relevant_context=["Telemetry: Missing", f"Household: {ctx.family_size} member(s)"],
                estimated_minutes=5,
            )
        )
    elif env.data_quality == "stale":
        age_text = (
            f"{env.freshness.freshness_minutes} minutes old"
            if env.freshness.freshness_minutes is not None
            else "older than 3 hours"
        )
        candidates.append(
            _CandidateRule(
                rule_id="data_stale_verify_before_exertion",
                title="Refresh stale readings before planning outdoor exertion",
                category="pollution_daily_routine",
                time_slot="morning",
                activity_group="outdoor",
                base_score=84,
                safety_critical=True,
                description=(
                    f"Latest air readings for {ctx.location_name} are {age_text} "
                    f"(last AQI {env.aqi_value if env.aqi_value is not None else 'N/A'}). "
                    "Treat conditions cautiously until refreshed."
                ),
                reasoning=(
                    "Urban PM2.5 and ozone can shift rapidly across rush hour and boundary-layer changes, "
                    "so telemetry older than 180 minutes may understate current street-level exposure."
                ),
                instructions=[
                    "Use the Refresh action before heading out for sustained runs or kids' outdoor play.",
                    "Limit peak-traffic kerbside routes if haze or traffic exhaust is noticeable.",
                    "Pair stale outdoor planning with indoor filtration or exhaust control.",
                ],
                expected_benefit="Reduces timing errors caused by outdated monitoring timestamps.",
                relevant_context=[f"Data Freshness: {env.freshness.label}", f"Location: {ctx.location_name}"],
                estimated_minutes=5,
            )
        )
    return candidates


def _evaluate_routine_and_outdoor_candidates(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Generate pollution daily routine and outdoor activity rules respecting hard safety thresholds."""
    candidates: List[_CandidateRule] = []
    high_pollution = env.aqi_tier >= 3 or (env.pm25_ugm3 is not None and env.pm25_ugm3 >= 55.5)
    moderate_or_threshold = (
        env.aqi_tier == 2
        or (env.aqi_value is not None and env.aqi_value >= ctx.aqi_alert_threshold)
    )
    habits_label = ", ".join(h.replace("_", " ") for h in ctx.outdoor_habits) or "general outdoor time"

    if high_pollution:
        if ctx.has_frequent_outdoor_habits:
            candidates.append(
                _CandidateRule(
                    rule_id="outdoor_high_aqi_move_indoors",
                    title="Shift high-effort outdoor exercise indoors today",
                    category="outdoor_activity",
                    time_slot="morning",
                    activity_group="indoor",
                    base_score=95,
                    safety_critical=True,
                    description=(
                        f"Your profile includes frequent outdoor activities ({habits_label}), while "
                        f"{ctx.location_name} shows AQI {env.aqi_value} ({env.aqi_category}). "
                        "Replace vigorous outdoor sessions with indoor mobility or low-intensity movement."
                    ),
                    reasoning=(
                        f"High ventilation rates during exercise multiply fine-particle inhalation when "
                        f"PM2.5 reaches {env.pm25_ugm3 if env.pm25_ugm3 is not None else 'elevated'} µg/m³."
                    ),
                    instructions=[
                        "Swap outdoor jogging or brisk sports for a 25-minute indoor yoga, stretching, or bodyweight circuit.",
                        "Run HEPA filtration or keep windows shut during workout hours to avoid indoor spike buildup.",
                        f"Wait until {env.best_window_label or 'verified AQI drops below 100'} for brief fresh-air errands.",
                    ],
                    expected_benefit="Cuts peak inhaled PM2.5 dose during deep breathing by more than 60%.",
                    relevant_context=[
                        f"AQI: {env.aqi_value} ({env.aqi_category})",
                        f"Outdoor habits: {habits_label}",
                    ],
                    estimated_minutes=25,
                )
            )
        candidates.append(
            _CandidateRule(
                rule_id="routine_n95_mask_high_pollution",
                title="Wear a well-fitted N95/FFP2 respirator for outdoor errands",
                category="pollution_daily_routine",
                time_slot="afternoon",
                activity_group="outdoor",
                base_score=90,
                safety_critical=True,
                description=(
                    f"Air quality in {ctx.location_name} is {env.aqi_category} (AQI {env.aqi_value}). "
                    "Use certified particulate protection for unavoidable daytime trips."
                ),
                reasoning=(
                    "Loose cloth or surgical masks let fine combustion particles bypass around cheek seals, "
                    "whereas snug N95/FFP2 respirators filter >=95% of PM2.5."
                ),
                instructions=[
                    "Press the nose clip firmly and check for air leaks before stepping into main streets.",
                    "Shorten continuous kerbside waiting near idling traffic or diesel buses.",
                    "Wash face and rinse eyes with clean water when returning indoors.",
                ],
                expected_benefit="Substantially lowers fine-particulate airway irritation during errands.",
                relevant_context=[
                    f"AQI: {env.aqi_value} ({env.aqi_category})",
                    f"Dominant pollutant: {(env.dominant_pollutant or 'PM2.5').upper()}",
                ],
                estimated_minutes=10,
            )
        )
    elif moderate_or_threshold:
        candidates.append(
            _CandidateRule(
                rule_id="outdoor_time_window_optimization",
                title="Time outdoor walk during the cleanest dispersion window",
                category="outdoor_activity",
                time_slot="afternoon" if env.best_window_label else "morning",
                activity_group="outdoor",
                base_score=79,
                description=(
                    f"Conditions in {ctx.location_name} are {env.aqi_category} (AQI {env.aqi_value}). "
                    f"Schedule {habits_label} {env.best_window_label or 'mid-afternoon when mixing winds peak'}."
                ),
                reasoning=(
                    "Surface pollution frequently peaks around calm early-morning and late-evening inversions, "
                    "whereas daytime thermal mixing improves dispersion."
                ),
                instructions=[
                    "Choose parks or shaded internal lanes at least 100 m away from arterial intersections.",
                    "Pace vigorous intervals lightly if sensitive members accompany you.",
                    "Track breathing comfort and hydrate consistently throughout the walk.",
                ],
                expected_benefit="Captures outdoor fitness benefits while trimming traffic-peak particle exposure.",
                relevant_context=[
                    f"AQI: {env.aqi_value} (alert threshold {ctx.aqi_alert_threshold})",
                    f"Outdoor habits: {habits_label}",
                ],
                estimated_minutes=30,
            )
        )
    elif env.data_quality in ("live", "partial"):
        candidates.append(
            _CandidateRule(
                rule_id="outdoor_favorable_window_walk",
                title="Take advantage of cleaner outdoor air for active movement",
                category="outdoor_activity",
                time_slot="morning",
                activity_group="outdoor",
                base_score=66 if ctx.has_frequent_outdoor_habits else 55,
                description=(
                    f"Current air quality in {ctx.location_name} is {env.aqi_category} (AQI {env.aqi_value}), "
                    "creating a safe window for outdoor activity."
                ),
                reasoning=(
                    "Low ambient particulate and gaseous concentrations make outdoor exercise low-risk while supporting "
                    "cardiovascular recovery and lower car dependence."
                ),
                instructions=[
                    "Target a 25–35 minute brisk walk, cycle, or family stretch outdoors.",
                    "Prefer green corridors or neighborhood paths over high-traffic junctions.",
                ],
                expected_benefit="Supports daily physical wellness with minimal pollution burden.",
                relevant_context=[f"AQI: {env.aqi_value} ({env.aqi_category})", f"Outdoor: {habits_label}"],
                estimated_minutes=30,
            )
        )
    else:
        candidates.append(
            _CandidateRule(
                rule_id="outdoor_light_visibility_check",
                title="Keep outdoor movement light and off arterial roads",
                category="outdoor_activity",
                time_slot="afternoon",
                activity_group="outdoor",
                base_score=58,
                description="Choose low-traffic green lanes and moderate pace while live pollutant coverage recovers.",
                reasoning="Arterial roadside particle concentrations can be multiples higher than quiet side streets.",
                instructions=[
                    "Stay at least one block back from major bus or truck corridors.",
                    "Switch indoors immediately if throat irritation or visible haze builds.",
                ],
                expected_benefit="Keeps routine activity balanced without risking unmonitored roadside spikes.",
                relevant_context=[f"Data status: {env.freshness.label}", f"Outdoor: {habits_label}"],
                estimated_minutes=20,
            )
        )

    return candidates


def _evaluate_indoor_candidates(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Generate indoor air rules tailored to purifier ownership, WFH routine, and pollution tier."""
    candidates: List[_CandidateRule] = []
    high_or_elevated = env.aqi_tier >= 3 or (env.pm25_ugm3 is not None and env.pm25_ugm3 >= 55.5)
    moderate = env.aqi_tier == 2 or env.stagnation_risk

    if ctx.has_purifier:
        candidates.append(
            _CandidateRule(
                rule_id="indoor_hepa_schedule_optimization",
                title="Stage HEPA purifier power ahead of evening cooking and stagnation",
                category="indoor_air",
                time_slot="evening",
                activity_group="indoor",
                base_score=86 if (high_or_elevated or env.stagnation_risk) else 68,
                safety_critical=high_or_elevated,
                description=(
                    f"With {max(1, ctx.purifier_count)} purifier(s) in your {ctx.home_type.replace('_', ' ')}, "
                    "keep living areas sealed and run medium-to-high CADR cycles through evening hours."
                ),
                reasoning=(
                    "Indoor cooking emissions and evening outdoor infiltration accumulate rapidly after sunset "
                    "unless HEPA airflow stays continuous."
                ),
                instructions=[
                    "Place the main unit at least 30 cm away from curtains or walls for unobstructed intake.",
                    "Vacuum the washable outer pre-filter weekly so fine HEPA pleats stay unblocked.",
                    "Close bedroom doors 45 minutes before sleep with the purifier set to quiet continuous mode.",
                ],
                expected_benefit="Maintains lower overnight PM2.5 indoors for restful sleep.",
                relevant_context=[
                    f"Filtration: {max(1, ctx.purifier_count)} HEPA purifier(s)",
                    f"Home: {ctx.home_type}",
                ],
                estimated_minutes=10,
            )
        )
    else:
        candidates.append(
            _CandidateRule(
                rule_id="indoor_no_purifier_source_control",
                title="Use kitchen exhaust and damp cleaning to curb indoor particles",
                category="indoor_air",
                time_slot="evening",
                activity_group="indoor",
                base_score=87 if (high_or_elevated or ctx.has_sensitive_members) else 72,
                safety_critical=high_or_elevated,
                description=(
                    "Because your home has no HEPA air purifier, stopping indoor particle sources and preventing "
                    "settled dust resuspension delivers the biggest indoor clean-air gain."
                ),
                reasoning=(
                    "Sauteing, frying, and dry sweeping release bursts of PM2.5 that linger indoors for hours "
                    "without active mechanical filtration."
                ),
                instructions=[
                    "Switch on your kitchen exhaust fan 5 minutes before cooking and leave it on 15 minutes after.",
                    "Wet-mop floors and wipe shelves with a damp microfiber cloth instead of dry sweeping.",
                    (
                        "Seal window gaps with rolled towels or weatherstripping while outdoor AQI exceeds 150."
                        if high_or_elevated
                        else "Monitor drafty balcony doors if road dust or nearby smoke rises."
                    ),
                ],
                expected_benefit="Reduces indoor peak PM2.5 from cooking and resuspended household dust without hardware cost.",
                relevant_context=["Filtration: No HEPA purifier", f"Home: {ctx.home_type}"],
                estimated_minutes=15,
            )
        )

    if high_or_elevated:
        candidates.append(
            _CandidateRule(
                rule_id="indoor_seal_windows_during_spike",
                title="Keep windows sealed and limit cross-drafts during elevated AQI",
                category="pollution_daily_routine",
                time_slot="afternoon",
                activity_group="indoor",
                base_score=91,
                safety_critical=True,
                description=(
                    f"Avoid opening windows for cross-ventilation while {ctx.location_name} remains at "
                    f"AQI {env.aqi_value} ({env.aqi_category})."
                ),
                reasoning=(
                    "High outdoor fine particulate concentrations infiltrate rapidly across open windows, "
                    "worsening indoor baseline quality within 15–30 minutes."
                ),
                instructions=[
                    "Keep balcony sliders and street-facing windows latched during afternoon/evening hours.",
                    "Use ceiling or circulating fans gently for comfort rather than drawing uncleaned outside air inside.",
                ],
                expected_benefit="Prevents outdoor particulate spikes from entering living and sleeping spaces.",
                relevant_context=[f"AQI: {env.aqi_value} ({env.aqi_category})"],
                estimated_minutes=5,
            )
        )
    elif env.data_quality in ("live", "partial") and env.aqi_tier <= 1 and not moderate:
        candidates.append(
            _CandidateRule(
                rule_id="indoor_clean_window_ventilation",
                title="Flush indoor CO₂ with a brief cross-breeze window cycle",
                category="indoor_air",
                time_slot="morning",
                activity_group="indoor",
                base_score=74 if ctx.is_wfh else 62,
                description=(
                    f"Outdoor AQI is safe ({env.aqi_value} · {env.aqi_category}). Open opposite windows for "
                    "15 minutes to refresh indoor oxygen and flush accumulated CO₂ and household VOCs."
                ),
                reasoning=(
                    "Occupied apartments accumulate CO₂ and indoor vapors quickly; low ambient AQI creates an ideal "
                    "natural purge window without raising indoor PM2.5."
                ),
                instructions=[
                    "Open windows on two opposite sides of your home for 15–20 minutes.",
                    "Pause cooking flames or aerosols while flushing the room air.",
                ],
                expected_benefit="Improves daytime alertness and reduces stale indoor CO₂ and humidity.",
                relevant_context=[f"AQI: {env.aqi_value} ({env.aqi_category})", f"Routine: {ctx.work_study_routine}"],
                estimated_minutes=15,
            )
        )

    if ctx.is_wfh:
        candidates.append(
            _CandidateRule(
                rule_id="wfh_desk_air_focus_hygiene",
                title="Maintain home-workspace air freshness through work blocks",
                category="indoor_air",
                time_slot="afternoon",
                activity_group="indoor",
                base_score=77,
                description=(
                    f"Working from home keeps you indoors for 8+ hours daily. Refresh desk air every 3 hours and "
                    "keep printers or chemical cleaners separated from your study zone."
                ),
                reasoning=(
                    "Continuous home occupancy raises workspace CO₂ and VOC levels by afternoon, contributing to "
                    "fatigue unless broken up with short airflow resets."
                ),
                instructions=[
                    "Step away for a 5-minute hydration break mid-afternoon away from kitchen fumes.",
                    "Position greenery and desk fans to avoid stagnant air pockets around monitors.",
                    "Avoid scented sprays or aerosol fresheners inside closed study rooms.",
                ],
                expected_benefit="Supports sharper cognitive focus and avoids afternoon indoor stuffiness.",
                relevant_context=["Routine: Work/study from home", f"Home: {ctx.home_type}"],
                estimated_minutes=10,
            )
        )

    return candidates


def _evaluate_travel_and_sustainability_candidates(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Generate personalized transportation and sustainable lifestyle actions using emission factors."""
    candidates: List[_CandidateRule] = []
    alt_mode, alt_label = suggest_best_commute_alternative(ctx.transport_mode, ctx.commute_distance_km)
    savings = compute_commute_savings(
        baseline_mode=ctx.transport_mode,
        alternative_mode=alt_mode,
        daily_distance_km=max(ctx.commute_distance_km, 8.0),
        days_per_week=max(ctx.commute_days_per_week, 3),
    )

    if not ctx.is_wfh and ctx.commute_distance_km > 0:
        if ctx.is_long_commuter:
            candidates.append(
                _CandidateRule(
                    rule_id="commute_long_exposure_shield",
                    title="Cut in-transit particle inhalation during long peak commutes",
                    category="transportation",
                    time_slot="morning",
                    activity_group="travel",
                    base_score=85 if env.aqi_tier >= 2 else 74,
                    description=(
                        f"Your {ctx.commute_distance_km:.0f} km daily commute ({ctx.commute_days_per_week} days/week via "
                        f"{TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)}) coincides with heavy road plumes."
                    ),
                    reasoning=(
                        "Stop-and-go highway corridors elevate in-cabin ultra-fine particles and NO₂ above neighborhood "
                        "station averages."
                    ),
                    instructions=[
                        (
                            "Switch vehicle climate control to Recirculate (not Fresh Air) while tailgating traffic or waiting at lights."
                            if ctx.transport_mode in ("petrol_car", "diesel_car", "carpool", "electric_vehicle")
                            else "Stand away from station diesel bus bays and carry a compact N95 mask on hazy days."
                        ),
                        "Leave 20 minutes earlier or shift return travel slightly off peak if your schedule allows.",
                    ],
                    expected_benefit="Substantially lowers peak in-transit ultrafine particle and NO₂ intake.",
                    relevant_context=[
                        f"Commute: {ctx.commute_distance_km:.0f} km/day · {ctx.commute_days_per_week}d/wk",
                        f"Mode: {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)}",
                    ],
                    estimated_minutes=10,
                )
            )

        if ctx.transport_mode in ("petrol_car", "diesel_car", "carpool", "electric_vehicle"):
            weekly_co2 = round(float(savings["weekly_saved_kg"]), 1)
            daily_co2 = round(float(savings["daily_saved_kg"]), 2)
            # Avoid claiming savings when alternative factor >= baseline factor
            if weekly_co2 > 0:
                candidates.append(
                    _CandidateRule(
                        rule_id="transport_shift_mode_co2_reduction",
                        title=f"Shift 2+ weekly trips toward {alt_label}",
                        category="transportation",
                        time_slot="afternoon",
                        activity_group="travel",
                        base_score=80 if ctx.is_long_commuter or "low_carbon_commute" in ctx.sustainability_preferences else 69,
                        description=(
                            f"Replacing {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)} on two or more "
                            f"{ctx.commute_distance_km:.0f} km commute days cuts ~{round(daily_co2 * 2, 1)} kg CO₂e per "
                            f"shifted pair ({weekly_co2} kg/wk at full shift)."
                        ),
                        reasoning=(
                            f"DEFRA/EPA passenger emission factors show {alt_label} produces {savings['reduction_pct']}% less CO₂e "
                            f"per km than {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)} while easing urban NO₂."
                        ),
                        instructions=[
                            f"Pick 2 predictable days this week to commute via {alt_label}.",
                            "Pre-load your transit card or coordinate a shared pickup window tonight.",
                        ],
                        expected_benefit=f"Saves ~{daily_co2} kg CO₂e per shifted commute day and cuts tailpipe particulates.",
                        relevant_context=[
                            f"Current mode: {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)}",
                            f"Distance: {ctx.commute_distance_km:.0f} km/day",
                        ],
                        estimated_minutes=15,
                        estimated_co2_saved_kg=round(daily_co2, 2),
                    )
                )
        elif ctx.transport_mode in ("metro_transit", "bicycle_walk"):
            petrol_comparison = compute_commute_savings(
                "petrol_car",
                ctx.transport_mode,
                ctx.commute_distance_km,
                max(1, ctx.commute_days_per_week),
            )
            candidates.append(
                _CandidateRule(
                    rule_id="transport_active_transit_route_optimize",
                    title="Use low-traffic feeder lanes on your active/transit route",
                    category="transportation",
                    time_slot="morning",
                    activity_group="travel",
                    base_score=76 if ctx.transport_mode == "bicycle_walk" else 70,
                    description=(
                        f"Your {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)} routine already avoids "
                        f"~{petrol_comparison['daily_saved_kg']} kg CO₂e per commute day compared with solo petrol driving."
                    ),
                    reasoning=(
                        "Choosing calmer parallel streets for walking or cycling legs reduces localized NO₂ and brake-dust "
                        "inhalation by moving away from exhaust plumes."
                    ),
                    instructions=[
                        "Walk or ride one street parallel to dense multi-lane arterials whenever possible.",
                        "Pause behind stop lines away from idling exhaust pipes at signal crossings.",
                    ],
                    expected_benefit=f"Sustains ~{petrol_comparison['weekly_saved_kg']} kg/wk avoided transport emissions with cleaner breathing.",
                    relevant_context=[
                        f"Current mode: {TRANSPORT_LABELS.get(ctx.transport_mode, ctx.transport_mode)}",
                        f"Commute: {ctx.commute_distance_km:.0f} km/day",
                    ],
                    estimated_minutes=10,
                    estimated_co2_saved_kg=round(float(petrol_comparison["daily_saved_kg"]), 2),
                )
            )
    else:
        # WFH / zero-commute sustainable travel & errand bundling
        candidates.append(
            _CandidateRule(
                rule_id="sustainability_bundle_errands_low_carbon",
                title="Consolidate neighborhood errands into one walk or zero-tailpipe loop",
                category="sustainable_lifestyle",
                time_slot="afternoon",
                activity_group="travel",
                base_score=67,
                description=(
                    "Because you avoid daily peak commuting, batching grocery, parcel, and local errands prevents short cold-start car trips."
                ),
                reasoning=(
                    "Cold engine starts over short trips emit disproportionately high NOx and particulates per kilometer "
                    "before catalytic converters warm up."
                ),
                instructions=[
                    "Combine evening errands into one walkable bag trip or low-emission e-bike/transit loop.",
                    "Avoid idling parked engines during quick pickups.",
                ],
                expected_benefit="Saves ~1.2 kg CO₂e per avoided 6 km cold-start errand loop.",
                relevant_context=[f"Routine: {ctx.work_study_routine}", "Focus: Errand consolidation"],
                estimated_minutes=15,
                estimated_co2_saved_kg=1.2,
            )
        )

    # Dedicated sustainability action for household energy / waste / plant-forward / plastic
    pref_set = set(ctx.sustainability_preferences)
    if "energy_efficiency" in pref_set or ctx.is_wfh:
        candidates.append(
            _CandidateRule(
                rule_id="sustainability_offpeak_energy_trim",
                title="Trim phantom workstation and appliance standby draw tonight",
                category="sustainable_lifestyle",
                time_slot="evening",
                activity_group="sustainability",
                base_score=68 if "energy_efficiency" in pref_set else 59,
                description=(
                    f"Shut down monitors, chargers, and entertainment strips at bedtime and shift heavy laundry/dish cycles "
                    f"away from peak evening grid stress in {ctx.city}."
                ),
                reasoning=(
                    "Reducing evening peak electricity demand eases regional fossil peaker generation, cutting both "
                    "carbon footprint and downwind SO₂/NOx emissions."
                ),
                instructions=[
                    "Flip power strips on monitors, docks, and chargers before bed.",
                    "Set AC thermostats 1–2°C higher (using fan circulation) when leaving rooms empty.",
                ],
                expected_benefit="Cuts ~0.9 kg CO₂e/day in household peak electricity draw.",
                relevant_context=["Sustainability: Energy efficiency", f"Routine: {ctx.work_study_routine}"],
                estimated_minutes=5,
                estimated_co2_saved_kg=0.9,
            )
        )
    else:
        candidates.append(
            _CandidateRule(
                rule_id="sustainability_zero_waste_reuse",
                title="Prep reusable bottles, cloth bags, and plant-rich dinner swaps",
                category="sustainable_lifestyle",
                time_slot="evening",
                activity_group="sustainability",
                base_score=64,
                description=(
                    "Stage reusable carryalls and swap one high-footprint household item tonight to shrink single-use waste and lifecycle emissions."
                ),
                reasoning=(
                    "Everyday material and food choices drive downstream methane and transport emissions alongside local air hygiene."
                ),
                instructions=[
                    "Place reusable grocery bags and stainless bottles by the main door for tomorrow.",
                    "Keep kitchen organics separated cleanly to curb methane-producing landfill waste.",
                ],
                expected_benefit="Avoids ~0.7 kg CO₂e in packaging and disposable lifecycle waste.",
                relevant_context=[f"Household: {ctx.family_size} member(s)", "Focus: Sustainable habits"],
                estimated_minutes=10,
                estimated_co2_saved_kg=0.7,
            )
        )

    return candidates


def _evaluate_family_and_weather_candidates(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Generate age-group-specific family precautions and weather-aware planning actions."""
    candidates: List[_CandidateRule] = []

    if ctx.has_sensitive_members or ctx.family_size >= 3:
        groups_desc: List[str] = []
        instructions: List[str] = []
        if ctx.has_children:
            groups_desc.append("children/infants")
            instructions.append(
                "Keep outdoor play to calm residential courtyards or shift crafts/reading indoors if AQI exceeds 100."
            )
            instructions.append("Wash children's hands and faces immediately after outdoor play.")
        if ctx.has_older_adults:
            groups_desc.append("older adults (65+)")
            instructions.append(
                "Schedule older family members' walks after mid-morning mist clears and keep steps unhurried."
            )
        if ctx.has_respiratory_sensitivity:
            groups_desc.append("respiratory-sensitive members")
            instructions.append(
                "Keep rescue inhalers or prescribed nasal rinses handy and monitor mild coughing or tightness."
            )
        if not instructions:
            instructions = [
                "Share today's air outlook at breakfast so school and work members pack masks or water.",
                "Prioritize the cleanest shared bedroom or living room for evening family rest.",
            ]

        score = 89 if (env.aqi_tier >= 2 and ctx.has_sensitive_members) else 73
        if env.aqi_tier >= 3 and ctx.has_sensitive_members:
            score = 94

        candidates.append(
            _CandidateRule(
                rule_id="family_sensitive_household_protection",
                title=f"Tailor daily exposure buffers for {', '.join(groups_desc) or 'your household'}",
                category="family_precautions",
                time_slot="morning",
                activity_group="indoor",
                base_score=score,
                safety_critical=bool(env.aqi_tier >= 3 and ctx.has_sensitive_members),
                description=(
                    f"Your {ctx.family_size}-person household includes {', '.join(groups_desc) or 'multiple members'}. "
                    f"Coordinate school, balcony, and recovery spaces around {ctx.location_name}'s air conditions."
                ),
                reasoning=(
                    "Developing lungs in children, reduced cardiovascular reserve in older adults, and sensitive airways "
                    "react strongly at lower PM2.5 and ozone levels than healthy young adults."
                ),
                instructions=instructions[:4],
                expected_benefit="Lowers symptom flare-ups across the most vulnerable household members.",
                relevant_context=[
                    f"Household: {ctx.family_size} member(s)",
                    f"Groups: {', '.join(groups_desc) or 'Mixed household'}",
                ],
                estimated_minutes=10,
            )
        )

    # Weather-aware planning card
    temp_str = _format_temp(env.temperature_c, ctx.temperature_unit)
    if env.is_rainy:
        candidates.append(
            _CandidateRule(
                rule_id="weather_rain_washout_commute_plan",
                title="Plan damp-weather travel during rain-assisted particle washout",
                category="weather_planning",
                time_slot="afternoon",
                activity_group="travel",
                base_score=76,
                description=(
                    f"Measured precipitation ({env.precipitation_mm:.1f} mm) in {ctx.location_name} helps wet-scrub "
                    "coarse dust, while slippery roads slow traffic."
                ),
                reasoning=(
                    "Rainfall captures suspended PM10 road dust, yet traffic slowdowns during rain can trap tailpipe fumes "
                    "in congested intersections."
                ),
                instructions=[
                    "Carry waterproof outerwear and add 10–15 minutes to transit connections.",
                    "Dry damp coats and shoes near an exhaust-ventilated entry to prevent indoor mold growth.",
                ],
                expected_benefit="Balances rain-scrubbed dust benefits with safe commute timing and dry indoor air.",
                relevant_context=[f"Precipitation: {env.precipitation_mm:.1f} mm", f"Temp: {temp_str}"],
                estimated_minutes=10,
            )
        )
    elif env.is_cold_inversion_risk or env.stagnation_risk:
        candidates.append(
            _CandidateRule(
                rule_id="weather_stagnation_inversion_buffer",
                title="Guard evening air against calm-wind stagnation trapping",
                category="weather_planning",
                time_slot="evening",
                activity_group="indoor",
                base_score=85 if env.aqi_tier >= 2 else 74,
                safety_critical=env.aqi_tier >= 3,
                description=(
                    f"Light wind ({env.wind_speed_kmh if env.wind_speed_kmh is not None else 'low'} km/h {env.wind_compass}) "
                    f"at {temp_str} creates atmospheric stagnation after dusk, trapping road smoke near street level."
                ),
                reasoning=(
                    "When surface winds drop below 8 km/h and evening temperatures cool, a low boundary-layer lid "
                    "prevents vehicle and biomass plumes from dispersing vertically."
                ),
                instructions=[
                    "Finish outdoor errands or dog walks before sunset when thermal mixing weakens.",
                    "Close perimeter windows tightly after 18:00 and avoid outdoor burning near balconies.",
                ],
                expected_benefit="Sidesteps sudden evening surface PM2.5 accumulation caused by stagnant winds.",
                relevant_context=[
                    f"Wind: {env.wind_speed_kmh} km/h {env.wind_compass}",
                    f"Temp: {temp_str}",
                ],
                estimated_minutes=10,
            )
        )
    elif env.temperature_c is not None and env.temperature_c >= 32.0:
        candidates.append(
            _CandidateRule(
                rule_id="weather_heat_ozone_afternoon_pacing",
                title="Avoid midday heat & sunlight-driven ozone buildup",
                category="weather_planning",
                time_slot="afternoon",
                activity_group="outdoor",
                base_score=78,
                description=(
                    f"Warm conditions ({temp_str}) intensify photochemical ozone formation and thermal strain "
                    f"across sunny midday hours in {ctx.location_name}."
                ),
                reasoning=(
                    "Bright sunlight and heat accelerate reactions between vehicle NOx and VOCs to elevate afternoon ozone."
                ),
                instructions=[
                    "Shift outdoor errands before 10:30 or toward evening breeze windows.",
                    "Hydrate proactively and shade sunlit west-facing windows indoors.",
                ],
                expected_benefit="Cuts afternoon ozone airway stress and indoor cooling demand.",
                relevant_context=[f"Temp: {temp_str}", f"Humidity: {env.humidity_pct or '—'}%"],
                estimated_minutes=10,
            )
        )
    else:
        candidates.append(
            _CandidateRule(
                rule_id="weather_dispersion_comfort_briefing",
                title="Align errands with daytime breeze & thermal comfort",
                category="weather_planning",
                time_slot="afternoon",
                activity_group="outdoor",
                base_score=60,
                description=(
                    f"Current weather in {ctx.location_name} sits at {temp_str} with "
                    f"{env.wind_speed_kmh if env.wind_speed_kmh is not None else 'moderate'} km/h winds ({env.wind_compass})."
                ),
                reasoning=(
                    "Matching ventilation and outdoor tasks to steady daytime wind direction clears street plumes faster."
                ),
                instructions=[
                    "Keep breathable layers ready for temperature dips between shade and open streets.",
                    "Check humidity comfort indoors and avoid overheating closed rooms.",
                ],
                expected_benefit="Optimizes outdoor comfort and prevents energy waste on unnecessary heating/cooling.",
                relevant_context=[
                    f"Temp: {temp_str}",
                    f"Wind: {env.wind_speed_kmh or '—'} km/h {env.wind_compass}",
                ],
                estimated_minutes=5,
            )
        )

    return candidates


def _resolve_conflicts_and_score(
    candidates: List[_CandidateRule],
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[_CandidateRule]:
    """Enforce safety conflict rules, history-aware score adjustments, and slot coverage."""
    high_pollution = env.aqi_tier >= 3 or (env.pm25_ugm3 is not None and env.pm25_ugm3 >= 55.5)

    filtered: List[_CandidateRule] = []
    seen_ids = set()
    for rule in candidates:
        if rule.rule_id in seen_ids:
            continue
        # Hard safety rule: NEVER recommend opening windows when pollution is unhealthy or missing
        if rule.rule_id == "indoor_clean_window_ventilation" and (
            high_pollution or env.data_quality in ("missing", "stale")
        ):
            continue
        # Hard lifestyle rule: never show daily commute shift to WFH users
        if rule.rule_id in ("commute_long_exposure_shield", "transport_shift_mode_co2_reduction") and ctx.is_wfh:
            continue

        score = rule.base_score
        # Threshold elevation boost
        if (
            env.aqi_value is not None
            and env.aqi_value >= ctx.aqi_alert_threshold
            and rule.category in ("pollution_daily_routine", "outdoor_activity", "family_precautions", "indoor_air")
        ):
            score += 4

        # Respect user's previous action outcomes softly without weakening safety-critical items
        if rule.rule_id in ctx.previous_skipped_rules and not rule.safety_critical:
            score -= 10
            rule.relevant_context.append("Adjusted priority (previously skipped)")
        elif rule.rule_id in ctx.previous_completed_rules:
            score -= 3
            rule.relevant_context.append("Habit reinforcement (completed before)")

        rule.base_score = max(15, min(99, score))
        seen_ids.add(rule.rule_id)
        filtered.append(rule)

    filtered.sort(key=lambda item: (-item.base_score, item.time_slot, item.rule_id))

    # Ensure top selected set covers all time slots AND activity groups cleanly
    selected: List[_CandidateRule] = filtered[:5]
    selected_ids = {r.rule_id for r in selected}

    for missing_slot in ("morning", "afternoon", "evening"):
        if not any(r.time_slot == missing_slot for r in selected):
            for cand in filtered:
                if cand.rule_id not in selected_ids and cand.time_slot == missing_slot:
                    selected.append(cand)
                    selected_ids.add(cand.rule_id)
                    break

    for missing_group in ("indoor", "outdoor", "travel", "sustainability"):
        if not any(r.activity_group == missing_group for r in selected):
            for cand in filtered:
                if cand.rule_id not in selected_ids and cand.activity_group == missing_group:
                    selected.append(cand)
                    selected_ids.add(cand.rule_id)
                    break

    for cand in filtered:
        if len(selected) >= 7:
            break
        if cand.rule_id not in selected_ids:
            selected.append(cand)
            selected_ids.add(cand.rule_id)

    selected.sort(key=lambda item: (-item.base_score, item.time_slot, item.rule_id))
    return selected[:8]


def build_plan_summary(
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
    items: List[RecommendationItem],
) -> str:
    """Create a deterministic, factual plan overview referencing actual validated state."""
    high_count = sum(1 for item in items if item.priority == "high")
    if env.data_quality == "missing":
        return (
            f"Conservative daily plan for {ctx.location_name}: live pollutant telemetry is unavailable, "
            f"so {len(items)} precautions prioritize indoor source control and cautious outdoor pacing."
        )
    if env.data_quality == "stale":
        return (
            f"Stale telemetry notice ({env.freshness.label}) in {ctx.location_name}: {len(items)} personalized "
            f"actions balance conservative health checks with your {ctx.work_study_routine.replace('_', ' ')} routine."
        )
    aqi_txt = f"AQI {env.aqi_value} ({env.aqi_category})" if env.aqi_value is not None else "Partial live telemetry"
    return (
        f"Prepared {len(items)} personalized actions for {ctx.location_name} under {aqi_txt}, "
        f"highlighting {high_count} high-priority safeguard(s) tailored to your household and commute."
    )


def generate_action_plan(
    user: Dict[str, Any],
    family_profile: Dict[str, Any],
    preferences: Dict[str, Any],
    snapshot: Optional[EnvironmentalSnapshotResponse],
    previous_actions: Optional[Dict[str, List[str]]] = None,
    plan_date: Optional[str] = None,
    location_key: Optional[str] = None,
) -> Tuple[ActionPlanResponse, ProcessedUserContext, ValidatedEnvironmentContext]:
    """Run the complete modular decision-engine pipeline deterministically."""
    now = datetime.now(timezone.utc)
    env_ctx = evaluate_environmental_context(snapshot)
    user_ctx = build_decision_context(
        user=user,
        family_profile=family_profile,
        preferences=preferences,
        env_ctx=env_ctx,
        previous_actions=previous_actions,
    )

    candidates: List[_CandidateRule] = []
    candidates.extend(_evaluate_data_status_candidates(user_ctx, env_ctx))
    candidates.extend(_evaluate_routine_and_outdoor_candidates(user_ctx, env_ctx))
    candidates.extend(_evaluate_indoor_candidates(user_ctx, env_ctx))
    candidates.extend(_evaluate_travel_and_sustainability_candidates(user_ctx, env_ctx))
    candidates.extend(_evaluate_family_and_weather_candidates(user_ctx, env_ctx))

    prioritized = _resolve_conflicts_and_score(candidates, user_ctx, env_ctx)

    items: List[RecommendationItem] = [
        RecommendationItem(
            id=f"act_{uuid.uuid4().hex[:10]}",
            rule_id=rule.rule_id,
            title=rule.title,
            category=rule.category,
            priority=_score_to_priority(rule.base_score),
            priority_score=rule.base_score,
            time_slot=rule.time_slot,
            activity_group=rule.activity_group,
            description=rule.description,
            reasoning=rule.reasoning,
            instructions=rule.instructions,
            expected_benefit=rule.expected_benefit,
            relevant_context=rule.relevant_context,
            supporting_environmental_info=env_ctx.supporting_info,
            data_freshness=env_ctx.freshness,
            estimated_minutes=rule.estimated_minutes,
            estimated_co2_saved_kg=rule.estimated_co2_saved_kg,
            status="pending",
            completed_at=None,
            ai_enhanced=False,
            ai_explanation=None,
        )
        for rule in prioritized
    ]

    summary_text = build_plan_summary(user_ctx, env_ctx, items)
    resolved_date = plan_date or now.strftime("%Y-%m-%d")
    resolved_loc_key = location_key or user_ctx.location_name.lower().replace(" ", "_")

    plan = ActionPlanResponse(
        id=f"plan_{uuid.uuid4().hex[:12]}",
        user_id=str(user.get("id") or user.get("_id") or ""),
        plan_date=resolved_date,
        location_key=resolved_loc_key,
        location_name=user_ctx.location_name,
        plan_summary=summary_text,
        ai_provider_status="fallback_deterministic",
        data_freshness=env_ctx.freshness,
        supporting_environmental_info=env_ctx.supporting_info,
        context_highlights=user_ctx.context_highlights,
        recommendations=items,
        completion_summary=compute_completion_summary(items),
        generated_at=now,
        updated_at=now,
    )
    return plan, user_ctx, env_ctx
