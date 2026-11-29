"""Context-aware conversational AI assistant grounded in live telemetry, rules & history."""

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import status
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.ai import (
    AiProviderStatus,
    AiStructuredResponse,
    BadgeTone,
    ChatMessageItem,
    ChatPromptRequest,
    ChatTurnResponse,
    ConversationDetailResponse,
    ConversationSummaryItem,
    GeminiChatStructuredSchema,
    SuggestedQuestionsResponse,
)
from app.models.auth import LocationInfo
from app.models.environment import EnvironmentalSnapshotResponse
from app.services.action_plan_service import build_location_key, get_or_create_today_plan
from app.services.engine.context_processor import (
    ProcessedUserContext,
    build_anonymized_prompt_context,
    build_decision_context,
)
from app.services.engine.emissions import (
    TRANSPORT_LABELS,
    compute_commute_savings,
    suggest_best_commute_alternative,
)
from app.services.engine.env_validator import (
    ValidatedEnvironmentContext,
    evaluate_environmental_context,
)
from app.services.engine.recommendation_explainer import _contains_unsafe_advice
from app.services.environment_service import get_current_environment
from app.services.external.gemini_client import GeminiClient
from app.services.profile_service import ensure_starter_family_and_preferences

CHAT_SYSTEM_INSTRUCTION = (
    "You are Aervana Intelligence, a calm, science-grounded environmental lifestyle assistant. "
    "Respond strictly using JSON matching the requested schema.\n"
    "RESPONSIBLE AI RULES:\n"
    "(1) Never fabricate AQI numbers, PM2.5/PM10 values, or station readings. When data_quality is "
    "'missing' or 'stale', explicitly state that live data is unavailable or outdated.\n"
    "(2) Separate factual measured/modeled environmental conditions (placed in environmental_context) "
    "from practical suggestions (placed in recommended_actions).\n"
    "(3) Keep all CO2e emission numbers and decision guidance grounded in the provided Python figures.\n"
    "(4) Never recommend opening windows or vigorous outdoor exercise when AQI >= 151 or PM2.5 >= 55.5 µg/m³.\n"
    "(5) Avoid unsupported medical diagnoses, cures, or prescriptions; keep tone informative and reassuring."
)

_MEDICAL_OVERCLAIM_PATTERNS = (
    r"\bdiagnos(?:e|is|ing)\b",
    r"\bcure[sd]?\b",
    r"\bprescrib(?:e|ed|ing)\b",
    r"\bguarantees?\s+(?:immunity|protection\s+from\s+disease)\b",
)

CORE_SUGGESTED_QUESTIONS = [
    "How is air quality in my location?",
    "What should my family do today?",
    "Should I plan outdoor exercise?",
    "How can I improve indoor air quality?",
    "What alternatives can I use for commuting?",
    "Why is PM2.5 important?",
    "How should I plan my day during winter smog?",
]


def _severity_to_badge_tone(env_ctx: ValidatedEnvironmentContext) -> BadgeTone:
    if env_ctx.data_quality in ("missing", "stale"):
        return "info" if env_ctx.data_quality == "missing" else "moderate"
    if env_ctx.aqi_tier >= 3:
        return "unhealthy"
    if env_ctx.aqi_tier == 2:
        return "sensitive"
    if env_ctx.aqi_tier == 1:
        return "moderate"
    return "good"


def _format_temp_pref(temp_c: Optional[float], unit: str) -> str:
    if temp_c is None:
        return "temperature unavailable"
    if unit == "fahrenheit":
        return f"{round((temp_c * 9 / 5) + 32, 1)}°F"
    return f"{round(temp_c, 1)}°C"


def _build_env_fact_line(ctx: ProcessedUserContext, env_ctx: ValidatedEnvironmentContext) -> str:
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
    temp_text = _format_temp_pref(env_ctx.temperature_c, ctx.temperature_unit)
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


def _passes_chat_guardrails(
    candidate: GeminiChatStructuredSchema,
    env_ctx: ValidatedEnvironmentContext,
) -> bool:
    """Verify AI output respects safety thresholds, data honesty, and non-medical bounds."""
    combined = " ".join(
        [
            candidate.short_answer,
            candidate.environmental_context,
            candidate.why_it_matters,
            *candidate.recommended_actions,
        ]
    )
    if _contains_unsafe_advice(combined, env_ctx):
        return False

    lowered = combined.lower()
    for pattern in _MEDICAL_OVERCLAIM_PATTERNS:
        if re.search(pattern, lowered):
            return False

    # When telemetry is missing, forbid pretending conditions are "safe" or "clean"
    if env_ctx.data_quality == "missing":
        if any(phrase in lowered for phrase in ("air is good today", "air quality is good", "safe to exercise outdoors freely")):
            return False

    return True


def _detect_question_topic(question: str, previous_messages: List[dict]) -> str:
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

    # Short follow-ups ("what about tonight?", "any alternatives?", "no purifier") inherit prior context
    if any(w in q for w in ("tonight", "evening", "afternoon", "morning", "tomorrow", "instead", "alternative", "more", "why")):
        for msg in reversed(previous_messages):
            if msg.get("role") == "user":
                prev_q = str(msg.get("content", "")).lower()
                if prev_q != q:
                    prior_topic = _detect_question_topic(prev_q, [])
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


def _build_deterministic_reply(
    *,
    question: str,
    previous_messages: List[dict],
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    plan_items: List[dict],
) -> AiStructuredResponse:
    """Produce deeply grounded, context-specific fallback structured answer across all scenarios."""
    raw_topic = _detect_question_topic(question, previous_messages)
    is_followup = raw_topic.startswith("followup:")
    topic = raw_topic.split(":", 1)[1] if is_followup else raw_topic

    env_fact = _build_env_fact_line(user_ctx, env_ctx)
    tone = _severity_to_badge_tone(env_ctx)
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


async def _load_user_and_env_context(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    location_name: Optional[str] = None,
    snapshot_override: Optional[EnvironmentalSnapshotResponse] = None,
) -> Tuple[ProcessedUserContext, ValidatedEnvironmentContext, List[dict], LocationInfo]:
    """Assemble all 8 context inputs (profile, location, AQ, weather, family, prefs, plan, history)."""
    user_id = str(current_user.get("id") or current_user.get("_id"))
    active_loc = current_user.get("active_location") or {}
    resolved_lat = lat if lat is not None else float(active_loc.get("lat", 28.5494))
    resolved_lon = lon if lon is not None else float(active_loc.get("lon", 77.2001))
    resolved_name = location_name or active_loc.get("name") or "South Delhi · Hauz Khas"

    loc_obj = LocationInfo(
        name=resolved_name,
        city=str(active_loc.get("city") or resolved_name),
        country=str(active_loc.get("country") or ""),
        lat=resolved_lat,
        lon=resolved_lon,
    )
    family_doc, pref_doc = ensure_starter_family_and_preferences(db, user_id, loc_obj)

    snapshot = snapshot_override
    if snapshot is None:
        try:
            snapshot = await get_current_environment(
                db=db,
                settings=settings,
                lat=resolved_lat,
                lon=resolved_lon,
                location_name=resolved_name,
                force_refresh=False,
            )
        except Exception:
            snapshot = None

    env_ctx = evaluate_environmental_context(snapshot)

    # Fetch today's existing action plan recommendations cleanly without slow extra Gemini re-enrichment
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    loc_key = build_location_key(resolved_name, resolved_lat, resolved_lon)
    existing_plan = db["action_plans"].find_one(
        {"user_id": user_id, "plan_date": today_str, "location_key": loc_key}
    )
    if existing_plan is None:
        try:
            # Generate deterministic starter plan silently (no Gemini call here) if user hasn't opened My Plan yet
            generated = await get_or_create_today_plan(
                db=db,
                settings=settings.model_copy(update={"gemini_api_key": ""}),
                current_user=current_user,
                lat=resolved_lat,
                lon=resolved_lon,
                location_name=resolved_name,
                snapshot_override=snapshot,
            )
            plan_items = [r.model_dump(mode="python") for r in generated.recommendations]
        except Exception:
            plan_items = []
    else:
        plan_items = list(existing_plan.get("recommendations", []))

    completed_rules = [p["rule_id"] for p in plan_items if p.get("status") == "completed" and p.get("rule_id")]
    skipped_rules = [p["rule_id"] for p in plan_items if p.get("status") == "skipped" and p.get("rule_id")]

    effective_user = dict(current_user)
    effective_user["active_location"] = loc_obj.model_dump()
    user_ctx = build_decision_context(
        user=effective_user,
        family_profile=family_doc,
        preferences=pref_doc,
        env_ctx=env_ctx,
        previous_actions={"completed": completed_rules, "skipped": skipped_rules},
    )
    return user_ctx, env_ctx, plan_items, loc_obj


def _build_tailored_questions(
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
) -> List[str]:
    """Return ordered suggested prompts prioritized for the user's current air & household context."""
    ordered = list(CORE_SUGGESTED_QUESTIONS)
    if env_ctx.is_cold_inversion_risk or env_ctx.stagnation_risk:
        q = "How should I plan my day during winter smog?"
        ordered.remove(q)
        ordered.insert(0, q)
    if user_ctx.has_frequent_outdoor_habits:
        q = "Should I plan outdoor exercise?"
        ordered.remove(q)
        ordered.insert(0, q)
    if not user_ctx.has_purifier:
        q = "How can I improve indoor air quality?"
        ordered.remove(q)
        ordered.insert(1, q)
    return ordered[:6]


def _serialize_conversation_detail(
    doc: dict,
    suggestions: Optional[List[str]] = None,
    context_summary: Optional[List[str]] = None,
) -> ConversationDetailResponse:
    messages = [ChatMessageItem(**m) for m in doc.get("messages", [])]
    return ConversationDetailResponse(
        id=str(doc.get("id") or doc["_id"]),
        user_id=str(doc["user_id"]),
        title=str(doc.get("title") or "Air Quality Conversation"),
        location_name=str(doc.get("location_name") or "Selected Zone"),
        messages=messages,
        suggested_questions=suggestions or list(CORE_SUGGESTED_QUESTIONS[:5]),
        context_summary=context_summary or [],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _get_owned_conversation(db: Database, user_id: str, conversation_id: str) -> dict:
    doc = db["ai_conversations"].find_one({"id": conversation_id})
    if doc is None:
        raise AervanaException(
            code="CONVERSATION_NOT_FOUND",
            message="Requested AI conversation could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if str(doc.get("user_id")) != user_id:
        raise AervanaException(
            code="FORBIDDEN_RESOURCE_ACCESS",
            message="You do not have permission to access another user's conversation.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return doc


def list_conversations(db: Database, user_id: str, limit: int = 25) -> List[ConversationSummaryItem]:
    cursor = (
        db["ai_conversations"]
        .find({"user_id": user_id}, {"messages.structured": 0})
        .sort("updated_at", DESCENDING)
        .limit(limit)
    )
    items: List[ConversationSummaryItem] = []
    for doc in cursor:
        msgs = doc.get("messages") or []
        last_preview = msgs[-1].get("content", "") if msgs else "New conversation"
        items.append(
            ConversationSummaryItem(
                id=str(doc.get("id") or doc["_id"]),
                title=str(doc.get("title") or "New Air Quality Chat"),
                location_name=str(doc.get("location_name") or "Selected Zone"),
                message_count=len(msgs),
                last_message_preview=last_preview[:100],
                created_at=doc["created_at"],
                updated_at=doc["updated_at"],
            )
        )
    return items


def create_conversation(
    db: Database,
    current_user: dict,
    title: Optional[str] = None,
) -> ConversationDetailResponse:
    now = datetime.now(timezone.utc)
    user_id = str(current_user.get("id") or current_user.get("_id"))
    loc_name = str((current_user.get("active_location") or {}).get("name") or "South Delhi · Hauz Khas")
    doc = {
        "id": f"conv_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "title": title or "New Air Quality Chat",
        "location_name": loc_name,
        "messages": [],
        "created_at": now,
        "updated_at": now,
    }
    db["ai_conversations"].insert_one(doc)
    return _serialize_conversation_detail(doc)


async def get_conversation_detail(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    conversation_id: str,
) -> ConversationDetailResponse:
    user_id = str(current_user.get("id") or current_user.get("_id"))
    doc = _get_owned_conversation(db, user_id, conversation_id)
    user_ctx, env_ctx, _, _ = await _load_user_and_env_context(
        db=db, settings=settings, current_user=current_user
    )
    return _serialize_conversation_detail(
        doc,
        suggestions=_build_tailored_questions(user_ctx, env_ctx),
        context_summary=user_ctx.context_highlights,
    )


def rename_conversation(
    *,
    db: Database,
    user_id: str,
    conversation_id: str,
    new_title: str,
) -> ConversationDetailResponse:
    doc = _get_owned_conversation(db, user_id, conversation_id)
    now = datetime.now(timezone.utc)
    db["ai_conversations"].update_one(
        {"id": conversation_id, "user_id": user_id},
        {"$set": {"title": new_title, "updated_at": now}},
    )
    doc["title"] = new_title
    doc["updated_at"] = now
    return _serialize_conversation_detail(doc)


def delete_conversation(*, db: Database, user_id: str, conversation_id: str) -> None:
    _get_owned_conversation(db, user_id, conversation_id)
    db["ai_conversations"].delete_one({"id": conversation_id, "user_id": user_id})


async def get_contextual_suggestions(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    snapshot_override: Optional[EnvironmentalSnapshotResponse] = None,
) -> SuggestedQuestionsResponse:
    user_ctx, env_ctx, _, _ = await _load_user_and_env_context(
        db=db,
        settings=settings,
        current_user=current_user,
        snapshot_override=snapshot_override,
    )
    return SuggestedQuestionsResponse(
        location_name=user_ctx.location_name,
        data_quality=env_ctx.data_quality,
        context_summary=user_ctx.context_highlights,
        suggested_questions=_build_tailored_questions(user_ctx, env_ctx),
    )


def _build_grounded_chat_prompt(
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


async def handle_chat_turn(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    payload: ChatPromptRequest,
    gemini_client: Optional[GeminiClient] = None,
    snapshot_override: Optional[EnvironmentalSnapshotResponse] = None,
) -> ChatTurnResponse:
    """Process one user prompt using full context, conversation history & Gemini guardrails."""
    user_id = str(current_user.get("id") or current_user.get("_id"))
    now = datetime.now(timezone.utc)

    if payload.conversation_id:
        conv_doc = _get_owned_conversation(db, user_id, payload.conversation_id)
    else:
        conv_doc = {
            "id": f"conv_{uuid.uuid4().hex[:12]}",
            "user_id": user_id,
            "title": payload.message[:54] + ("…" if len(payload.message) > 54 else ""),
            "location_name": payload.location_name or "Selected Zone",
            "messages": [],
            "created_at": now,
            "updated_at": now,
        }
        db["ai_conversations"].insert_one(conv_doc)

    prior_messages = list(conv_doc.get("messages", []))
    user_ctx, env_ctx, plan_items, loc_obj = await _load_user_and_env_context(
        db=db,
        settings=settings,
        current_user=current_user,
        lat=payload.lat,
        lon=payload.lon,
        location_name=payload.location_name,
        snapshot_override=snapshot_override,
    )

    fallback_structured = _build_deterministic_reply(
        question=payload.message,
        previous_messages=prior_messages,
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        plan_items=plan_items,
    )

    client = gemini_client or GeminiClient(settings)
    provider_status: AiProviderStatus = "fallback_deterministic"
    used_model: Optional[str] = None
    final_structured = fallback_structured

    if client.is_configured:
        prompt = _build_grounded_chat_prompt(
            payload.message, prior_messages, user_ctx, env_ctx, plan_items
        )
        parsed = await client.generate_structured_json(
            system_instruction=CHAT_SYSTEM_INSTRUCTION,
            user_prompt=prompt,
            response_schema=GeminiChatStructuredSchema,
            max_output_tokens=1100,
        )
        if isinstance(parsed, GeminiChatStructuredSchema) and _passes_chat_guardrails(parsed, env_ctx):
            provider_status = "gemini_validated"
            used_model = client.last_used_model
            final_structured = AiStructuredResponse(
                badge=parsed.badge,
                badge_tone=parsed.badge_tone,
                short_answer=parsed.short_answer,
                environmental_context=parsed.environmental_context,
                recommended_actions=parsed.recommended_actions,
                why_it_matters=parsed.why_it_matters,
                follow_up_suggestions=(
                    parsed.follow_up_suggestions or fallback_structured.follow_up_suggestions
                ),
                source_attribution=fallback_structured.source_attribution,
            )

    user_msg = ChatMessageItem(
        id=f"msg_{uuid.uuid4().hex[:10]}",
        role="user",
        content=payload.message,
        created_at=now,
    )
    assistant_now = datetime.now(timezone.utc)
    assistant_msg = ChatMessageItem(
        id=f"msg_{uuid.uuid4().hex[:10]}",
        role="assistant",
        content=final_structured.short_answer,
        structured=final_structured,
        ai_provider_status=provider_status,
        ai_model=used_model,
        created_at=assistant_now,
    )

    updated_messages = prior_messages + [
        user_msg.model_dump(mode="python"),
        assistant_msg.model_dump(mode="python"),
    ]
    # Keep MongoDB Atlas M0 thread documents bounded cleanly (last 60 turns per thread)
    if len(updated_messages) > 60:
        updated_messages = updated_messages[-60:]

    auto_title = conv_doc.get("title") or "New Air Quality Chat"
    if len(prior_messages) == 0 or auto_title == "New Air Quality Chat":
        auto_title = payload.message[:54] + ("…" if len(payload.message) > 54 else "")

    db["ai_conversations"].update_one(
        {"id": conv_doc["id"], "user_id": user_id},
        {
            "$set": {
                "title": auto_title,
                "location_name": loc_obj.name,
                "messages": updated_messages,
                "updated_at": assistant_now,
            }
        },
    )

    conv_doc["title"] = auto_title
    conv_doc["location_name"] = loc_obj.name
    conv_doc["messages"] = updated_messages
    conv_doc["updated_at"] = assistant_now

    tailored_suggestions = _build_tailored_questions(user_ctx, env_ctx)
    detail = _serialize_conversation_detail(
        conv_doc,
        suggestions=tailored_suggestions,
        context_summary=user_ctx.context_highlights,
    )
    return ChatTurnResponse(
        conversation=detail,
        assistant_message=assistant_msg,
        suggested_questions=tailored_suggestions,
    )
