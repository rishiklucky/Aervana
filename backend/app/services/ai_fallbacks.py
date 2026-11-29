"""Deterministic topic-aware AI fallback builders and strict context grounders."""

import json
from typing import List, Optional, Tuple

from app.models.ai import AiStructuredResponse, BadgeTone
from app.services.engine.context_processor import (
    ProcessedUserContext,
    build_anonymized_prompt_context,
)
from app.services.engine.emissions import (
    TRANSPORT_LABELS,
    compute_commute_savings,
    suggest_best_commute_alternative,
)
from app.services.engine.env_validator import ValidatedEnvironmentContext


def severity_to_badge_tone(env_ctx: ValidatedEnvironmentContext) -> BadgeTone:
    """Map environmental severity and data quality into semantic UI badge tone."""
    if env_ctx.data_quality in ("missing", "stale"):
        return "info" if env_ctx.data_quality == "missing" else "moderate"
    if env_ctx.aqi_tier >= 3:
        return "unhealthy"
    if env_ctx.aqi_tier == 2:
        return "sensitive"
    if env_ctx.aqi_tier == 1:
        return "moderate"
    return "good"


def format_temp_pref(temp_c: Optional[float], unit: str) -> str:
    """Format Celsius temperature using user Celsius or Fahrenheit preference."""
    if temp_c is None:
        return "temperature unavailable"
    if unit == "fahrenheit":
        return f"{round((temp_c * 9 / 5) + 32, 1)}°F"
    return f"{round(temp_c, 1)}°C"


def build_env_fact_line(ctx: ProcessedUserContext, env_ctx: ValidatedEnvironmentContext) -> str:
    """Create strict factual sentence clearly distinguishing measured, stale, and missing data."""
    if env_ctx.data_quality == "missing":
        return (
            f"Real-time air quality measurements for {ctx.location_name} are currently unavailable "
            f"({env_ctx.freshness.label}). Weather and pollutant concentrations cannot be confirmed live."
        )
    parts: List[str] = []
    if env_ctx.aqi_value is not None:
        parts.append(f"US EPA AQI {env_ctx.aqi_value} ({env_ctx.aqi_category})")
    if env_ctx.pm25_ugm3 is not None:
        parts.append(f"PM2.5 {env_ctx.pm25_ugm3} µg/m³")
    if env_ctx.pm10_ugm3 is not None:
        parts.append(f"PM10 {env_ctx.pm10_ugm3} µg/m³")
    temp_text = format_temp_pref(env_ctx.temperature_c, ctx.temperature_unit)
    wind_text = (
        f"wind {env_ctx.wind_speed_kmh} km/h {env_ctx.wind_compass}"
        if env_ctx.wind_speed_kmh is not None
        else "wind unavailable"
    )
    stale_note = (
        f" Note: telemetry is {env_ctx.freshness.label.lower()}."
        if env_ctx.freshness.is_stale
        else f" Status: {env_ctx.freshness.label}."
    )
    return (
        f"Current conditions in {ctx.location_name}: {', '.join(parts)}; weather {temp_text}, "
        f"{wind_text}.{stale_note}"
    )


def detect_question_topic(question: str, previous_messages: List[dict]) -> str:
    """Classify the user's question and handle short contextual follow-ups cleanly."""
    q = question.lower().strip()

    if any(w in q for w in ("pm2.5", "pm 2.5", "fine particle", "particulate matter", "why is pm")):
        return "pm25_science"
    if any(w in q for w in ("winter smog", "inversion", "smog", "haze", "fog", "stagnation")):
        return "winter_smog"
    if any(w in q for w in ("commut", "travel", "metro", "car", "bus", "drive", "cycl", "walk to work", "transport")):
        return "commute"
    if any(w in q for w in ("exercise", "run", "jog", "workout", "gym", "cycling", "morning walk", "evening walk", "outdoor")):
        return "outdoor_exercise"
    if any(w in q for w in ("indoor", "ventilat", "window", "purifier", "hepa", "cook", "exhaust")):
        return "indoor_air"
    if any(w in q for w in ("family", "child", "kid", "parent", "elder", "senior", "household", "what should")):
        return "family_plan"
    if any(w in q for w in ("how is air", "aqi", "air quality", "pollution level", "current air", "weather")):
        return "air_status"

    if any(w in q for w in ("tonight", "evening", "afternoon", "morning", "tomorrow", "instead", "alternative", "more", "why")):
        for msg in reversed(previous_messages):
            if msg.get("role") == "user":
                prev_q = str(msg.get("content", "")).lower()
                if prev_q != q:
                    prior_topic = detect_question_topic(prev_q, [])
                    if prior_topic != "general":
                        return f"followup:{prior_topic}"
    return "general"


def _reply_air_status(
    user_ctx: ProcessedUserContext, env_ctx: ValidatedEnvironmentContext, top_plan_titles: List[str]
) -> Tuple[str, str, List[str], str, List[str]]:
    """Build deterministic guidance for air-quality status inquiries."""
    if env_ctx.data_quality == "missing":
        badge = "Telemetry Unavailable"
        short = (
            f"Live air quality figures for {user_ctx.location_name} could not be confirmed right now, "
            "so Aervana avoids guessing AQI levels and recommends conservative low-exertion precautions."
        )
        actions = [
            "Refresh again shortly once monitoring stations or Copernicus CAMS telemetry reconnect.",
            "Run your kitchen exhaust fan while cooking and check outside haze visually before long workouts.",
        ]
    elif env_ctx.data_quality == "stale":
        badge = f"Stale · Last AQI {env_ctx.aqi_value or 'N/A'}"
        short = (
            f"The most recent reading for {user_ctx.location_name} is outdated ({env_ctx.freshness.label}). "
            f"Last recorded index was {env_ctx.aqi_value} ({env_ctx.aqi_category}), so refresh before sustained outdoor plans."
        )
        actions = [
            "Avoid high-exertion outdoor sessions until updated live readings confirm safe air.",
            "Keep indoor filtration or exhaust ventilation active through evening traffic peaks.",
        ]
    else:
        badge = f"AQI {env_ctx.aqi_value} · {env_ctx.aqi_category}"
        short = (
            f"Air quality in {user_ctx.location_name} is currently {env_ctx.aqi_category} "
            f"(US EPA AQI {env_ctx.aqi_value}, dominant {(env_ctx.dominant_pollutant or 'pm25').upper()})."
        )
        actions = top_plan_titles or [
            "Follow your My Plan priority timing windows around afternoon dispersion.",
        ]
    why = (
        "Distinguishing calculated AQI indices, raw PM2.5 mass concentration (µg/m³), and timestamp freshness "
        "prevents mistaking outdated or calm-wind pockets for clean ambient air."
    )
    return badge, short, actions, why, ["What should my family do today?", "Should I plan outdoor exercise?"]


def _reply_outdoor_exercise(
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    high_pollution: bool,
) -> Tuple[str, str, List[str], str, List[str]]:
    """Build deterministic guidance for outdoor workout and activity questions."""
    if high_pollution:
        badge = "Shift Indoors"
        short = (
            f"Postpone vigorous outdoor exercise in {user_ctx.location_name} today. "
            f"With AQI {env_ctx.aqi_value} ({env_ctx.aqi_category}), substitute indoor training instead."
        )
        actions = [
            "Move cardio/fitness to indoor stretching, mobility circuits, or stationary exercise away from cooking smoke.",
            "Wear a snug N95/FFP2 respirator if an outdoor errand is unavoidable.",
        ]
    elif env_ctx.data_quality == "missing":
        badge = "Use Caution · Missing Feed"
        short = (
            "Live pollutant levels are unavailable right now, so keep outdoor exertion light and away from busy roads "
            "until real readings confirm favorable dispersion."
        )
        actions = [
            "Choose low-traffic greenways and reduce intensity if hazy skies or eye/throat irritation appear.",
            "Refresh air telemetry before scheduling long endurance runs.",
        ]
    elif env_ctx.aqi_tier == 2 or (env_ctx.aqi_value is not None and env_ctx.aqi_value >= user_ctx.aqi_alert_threshold):
        badge = "Time Around Dispersion"
        short = (
            f"Keep workouts moderate and schedule outdoor walks {env_ctx.best_window_label or 'during mid-afternoon dispersion'}."
        )
        actions = [
            "Stay at least 100 m back from arterial traffic junctions where NO₂ and exhaust particles spike.",
            "Shorten duration for sensitive household members if mist or smoke lingers.",
        ]
    else:
        badge = "Favorable Window"
        short = (
            f"Conditions look supportive for outdoor exercise in {user_ctx.location_name} "
            f"(AQI {env_ctx.aqi_value}, {env_ctx.aqi_category})."
        )
        actions = [
            "Enjoy a 25–35 minute walk or cycle along calmer green corridors.",
            "Avoid lingering behind idling vehicles at intersections.",
        ]
    why = (
        "During aerobic exertion, minute ventilation increases several-fold, drawing fine particles deeper "
        "into lower airways when ambient PM2.5 is elevated."
    )
    return badge, short, actions, why, ["How can I improve indoor air quality?", "How should I plan my day during winter smog?"]


def _reply_indoor_air(
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    high_pollution: bool,
    missing_or_stale: bool,
) -> Tuple[str, str, List[str], str, List[str]]:
    """Build deterministic guidance for indoor ventilation and HEPA usage."""
    if high_pollution or missing_or_stale:
        badge = "Seal & Filter Indoors"
        purifier_note = (
            f"Run your {max(1, user_ctx.purifier_count)} HEPA purifier(s) continuously indoors."
            if user_ctx.has_purifier
            else "Since you don't have a HEPA purifier, focus on kitchen exhaust and damp cleaning to curb indoor particles."
        )
        short = f"Keep windows closed during elevated/unverified conditions in {user_ctx.location_name}. {purifier_note}"
        actions = (
            [
                "Position HEPA units 30 cm off walls and close bedroom doors 45 minutes before sleep.",
                "Always run the kitchen range hood while cooking to capture indoor combustion spikes.",
            ]
            if user_ctx.has_purifier
            else [
                "Run kitchen exhaust 5 minutes before and 15 minutes after cooking; wet-mop instead of dry sweeping.",
                "Avoid incense, candles, and smoke sprays, and seal balcony draft gaps while AQI stays high.",
            ]
        )
    else:
        badge = "Brief Cross-Ventilation OK"
        short = (
            f"Ambient air is low-risk ({env_ctx.aqi_category}), making a 15-minute cross-breeze purge effective "
            "for refreshing indoor CO₂ and kitchen moisture."
        )
        actions = [
            "Open opposite windows briefly during breezy daytime hours, especially for work-from-home rooms.",
            "Use kitchen exhaust during high-heat cooking and wipe dust with damp microfiber cloths.",
        ]
    why = (
        "Indoor particle spikes often come from both outdoor infiltration during smog episodes and unvented "
        "household cooking or dry sweeping."
    )
    return badge, short, actions, why, ["What should my family do today?", "Why is PM2.5 important?"]


def _reply_commute(user_ctx: ProcessedUserContext) -> Tuple[str, str, List[str], str, List[str]]:
    """Build deterministic commute savings comparison guidance."""
    alt_mode, alt_label = suggest_best_commute_alternative(
        user_ctx.transport_mode, user_ctx.commute_distance_km
    )
    if user_ctx.is_wfh:
        badge = "Remote Routine Advantage"
        short = (
            "Since your profile shows a remote/home-based routine, you avoid daily peak commuter emissions. "
            "Batch neighborhood errands into one walkable loop or transit trip."
        )
        actions = [
            "Consolidate local errands to avoid short cold-start car trips (~1.2 kg CO₂e saved per 6 km batch).",
            "Walk on quieter parallel lanes away from dense main-road traffic fumes.",
        ]
    else:
        savings = compute_commute_savings(
            user_ctx.transport_mode,
            alt_mode,
            max(user_ctx.commute_distance_km, 8.0),
            max(user_ctx.commute_days_per_week, 3),
        )
        if savings["daily_saved_kg"] > 0:
            badge = f"Save ~{savings['weekly_saved_kg']} kg CO₂e/wk"
            short = (
                f"Switching from {TRANSPORT_LABELS.get(user_ctx.transport_mode, user_ctx.transport_mode)} to "
                f"{alt_label} over your {user_ctx.commute_distance_km:.0f} km daily commute saves ~"
                f"{savings['daily_saved_kg']} kg CO₂e per shifted day ({savings['reduction_pct']}% reduction)."
            )
            actions = [
                f"Test {alt_label} on 2 consistent commute days per week.",
                "Keep cabin HVAC on Recirculate in congested stop-and-go queues to cut in-car ultrafine particles.",
            ]
        else:
            petrol_cmp = compute_commute_savings(
                "petrol_car",
                user_ctx.transport_mode,
                max(user_ctx.commute_distance_km, 8.0),
                max(user_ctx.commute_days_per_week, 3),
            )
            badge = f"Avoiding ~{petrol_cmp['weekly_saved_kg']} kg CO₂e/wk"
            short = (
                f"Your {TRANSPORT_LABELS.get(user_ctx.transport_mode, user_ctx.transport_mode)} commute is already "
                f"low-carbon, avoiding ~{petrol_cmp['daily_saved_kg']} kg CO₂e/day vs solo petrol driving."
            )
            actions = [
                "Stay one block off multi-lane arterial roads on walking/cycling feeder legs.",
                "Carry a snug N95 mask on polluted days when waiting near idling buses.",
            ]
    why = (
        "DEFRA/EPA passenger emission factors show rail/metro and active travel emit 65–100% less CO₂e per km "
        "than solo fossil-fuel cars, though personal trip swaps trim personal footprint rather than changing neighborhood AQI overnight."
    )
    return badge, short, actions, why, ["How is air quality in my location?", "Should I plan outdoor exercise?"]


def _reply_pm25_science(
    user_ctx: ProcessedUserContext, env_ctx: ValidatedEnvironmentContext
) -> Tuple[str, str, List[str], str, List[str]]:
    """Explain PM2.5 health mechanism grounded in current regional mass concentration."""
    pm_text = (
        f"Currently measured/modeled PM2.5 in {user_ctx.location_name} is {env_ctx.pm25_ugm3} µg/m³."
        if env_ctx.pm25_ugm3 is not None
        else f"Live PM2.5 concentration for {user_ctx.location_name} is not currently available."
    )
    short = (
        f"PM2.5 refers to airborne particles smaller than 2.5 micrometers — roughly 30x thinner than human hair. "
        f"{pm_text}"
    )
    actions = [
        "Check PM2.5 concentrations and data timestamps alongside US EPA AQI before sustained outdoor activity.",
        "Minimize indoor combustion (unvented frying smoke, incense) and use HEPA/N95 barriers during peaks.",
    ]
    why = (
        "Unlike coarse road dust filtered out in the nose and upper throat, tiny combustion and secondary aerosol "
        "particles (PM2.5) stay airborne for hours and travel deep into the lower airways."
    )
    return "Fine Particulate Guide", short, actions, why, ["How can I improve indoor air quality?", "How should I plan my day during winter smog?"]


def _reply_winter_smog(
    env_ctx: ValidatedEnvironmentContext, high_pollution: bool
) -> Tuple[str, str, List[str], str, List[str]]:
    """Build thermal inversion and winter smog strategy."""
    badge = "Inversion & Smog Plan" if (env_ctx.stagnation_risk or high_pollution) else "Seasonal Smog Prep"
    short = (
        f"Winter smog intensifies when cool air and calm winds (<8 km/h) trap vehicle, dust, and biomass emissions "
        f"near street level. Shift outdoors tasks toward mid-afternoon mixing hours ({env_ctx.best_window_label or '13:00–16:00'}) "
        "and seal indoor rooms by dusk."
    )
    actions = [
        "Move kids' play and walks out of chilly early mornings and post-sunset calm windows.",
        "Seal window drafts by evening, run exhaust during dinner cooking, and stage HEPA filtration before bedtime.",
        "Prefer low-exposure indoor workouts and N95 respirators on high-haze errands.",
    ]
    why = (
        "Cool nocturnal surface inversions act like a low atmospheric ceiling, causing ground-level PM2.5 to "
        "accumulate sharply even when daytime traffic stays unchanged."
    )
    return badge, short, actions, why, ["What should my family do today?", "Should I plan outdoor exercise?"]


def _reply_family_or_general(
    user_ctx: ProcessedUserContext, is_followup: bool, top_plan_titles: List[str]
) -> Tuple[str, str, List[str], str, List[str]]:
    """Build household-scoped contextual summary fallback."""
    badge = f"Household Plan ({user_ctx.family_size})"
    family_note = (
        "with sensitive age/health groups in your household"
        if user_ctx.has_sensitive_members
        else f"for your {user_ctx.family_size}-person household"
    )
    followup_prefix = "Building on our discussion: " if is_followup else ""
    short = (
        f"{followup_prefix}Prioritize indoor clean-air buffering and well-timed routines {family_note} in "
        f"{user_ctx.location_name}. "
        + (f"Top active action: \"{top_plan_titles[0]}\"." if top_plan_titles else "")
    )
    actions = top_plan_titles or [
        "Time essential outdoor trips during the cleanest daytime dispersion window.",
        "Run kitchen exhaust during meals and avoid dry-dusting settled indoor particles.",
        "Review My Daily Action Plan tabs to track morning, afternoon, and evening steps.",
    ]
    why = (
        "Coordinating household habits—timing outdoor play, reducing indoor cooking smoke, and matching commute mode "
        "choices—cuts peak daily particle exposure without unnecessary disruption."
    )
    return (
        badge,
        short,
        actions,
        why,
        [
            "Should I plan outdoor exercise?",
            "How can I improve indoor air quality?",
            "What alternatives can I use for commuting?",
        ],
    )


def build_deterministic_reply(
    *,
    question: str,
    previous_messages: List[dict],
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    plan_items: List[dict],
) -> AiStructuredResponse:
    """Produce deeply grounded, context-specific fallback structured answer across all scenarios."""
    raw_topic = detect_question_topic(question, previous_messages)
    is_followup = raw_topic.startswith("followup:")
    topic = raw_topic.split(":", 1)[1] if is_followup else raw_topic

    env_fact = build_env_fact_line(user_ctx, env_ctx)
    tone = severity_to_badge_tone(env_ctx)
    high_pollution = env_ctx.aqi_tier >= 3 or (env_ctx.pm25_ugm3 is not None and env_ctx.pm25_ugm3 >= 55.5)
    missing_or_stale = env_ctx.data_quality in ("missing", "stale")
    top_plan_titles = [p.get("title") for p in plan_items[:3] if p.get("title")]

    topic_builders = {
        "air_status": lambda: _reply_air_status(user_ctx, env_ctx, top_plan_titles),
        "outdoor_exercise": lambda: _reply_outdoor_exercise(user_ctx, env_ctx, high_pollution),
        "indoor_air": lambda: _reply_indoor_air(user_ctx, env_ctx, high_pollution, missing_or_stale),
        "commute": lambda: _reply_commute(user_ctx),
        "pm25_science": lambda: _reply_pm25_science(user_ctx, env_ctx),
        "winter_smog": lambda: _reply_winter_smog(env_ctx, high_pollution),
    }
    builder = topic_builders.get(
        topic, lambda: _reply_family_or_general(user_ctx, is_followup, top_plan_titles)
    )
    badge, short, actions, why, follow_ups = builder()

    if is_followup and not short.lower().startswith(("building on", "following up")):
        short = f"Following up on {topic.replace('_', ' ')}: {short}"

    return AiStructuredResponse(
        badge=badge,
        badge_tone=tone,
        short_answer=short,
        environmental_context=env_fact,
        recommended_actions=actions[:5],
        why_it_matters=why,
        follow_up_suggestions=follow_ups[:3],
        source_attribution=f"{env_ctx.supporting_info.source} · {env_ctx.freshness.label}",
    )


def build_grounded_chat_prompt(
    question: str,
    prior_messages: List[dict],
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    plan_items: List[dict],
) -> str:
    """Build PII-stripped Gemini prompt containing validated context, math, and recent turns."""
    anon_context = build_anonymized_prompt_context(user_ctx, env_ctx)
    alt_mode, alt_label = suggest_best_commute_alternative(
        user_ctx.transport_mode, user_ctx.commute_distance_km
    )
    commute_savings = compute_commute_savings(
        user_ctx.transport_mode,
        alt_mode,
        max(user_ctx.commute_distance_km, 8.0),
        max(user_ctx.commute_days_per_week, 3),
    )
    grounded_payload = {
        "anonymized_profile_and_environment": anon_context,
        "computed_commute_savings": {
            "recommended_alternative": alt_label,
            "daily_saved_kg": commute_savings["daily_saved_kg"],
            "weekly_saved_kg": commute_savings["weekly_saved_kg"],
            "reduction_pct": commute_savings["reduction_pct"],
        },
        "active_daily_recommendations": [
            {
                "title": item.get("title"),
                "category": item.get("category"),
                "priority": item.get("priority"),
                "status": item.get("status"),
            }
            for item in plan_items[:5]
        ],
        "recent_conversation_turns": [
            {"role": m.get("role"), "text": str(m.get("content", ""))[:240]}
            for m in prior_messages[-6:]
        ],
    }
    return (
        f"USER QUESTION: {question}\n\n"
        f"GROUNDED CONTEXT (NO PII):\n{json.dumps(grounded_payload, ensure_ascii=False)}"
    )
