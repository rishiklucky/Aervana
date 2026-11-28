"""Gemini recommendation enrichment, guardrail validation, and deterministic explainer."""

import json
import re
from typing import Any, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.models.action_plan import (
    ActionExplanationResponse,
    ActionPlanResponse,
    GeminiPlanEnrichmentSchema,
    GeminiRecommendationPatch,
    RecommendationItem,
)
from app.services.engine.context_processor import (
    ProcessedUserContext,
    build_anonymized_prompt_context,
)
from app.services.engine.env_validator import ValidatedEnvironmentContext
from app.services.external.gemini_client import GeminiClient

SYSTEM_INSTRUCTION = (
    "You are Aervana's environmental intelligence explainer. "
    "You ONLY receive anonymized context and Python-validated recommendation candidates. "
    "RULES: "
    "(1) Never invent or change AQI numbers, pollutant concentrations, or emission statistics. "
    "(2) Never suggest opening windows or strenuous outdoor exercise when AQI >= 151 or PM2.5 >= 55.5 µg/m³. "
    "(3) Keep explanations warm, practical, specific to the household context, and grounded strictly in provided facts."
)

_UNSAFE_HIGH_AQI_PATTERNS = (
    r"\bopen\s+(your\s+|all\s+|the\s+)?windows\b",
    r"\bopen\s+up\s+windows\b",
    r"\bnatural\s+cross[- ]?ventilation\b",
    r"\bgo\s+(out\s+)?for\s+(a\s+)?(run|jog|sprint)\b",
    r"\bvigorous\s+outdoor\b",
)

_INVENTED_NUMBER_PATTERN = re.compile(
    r"\b(?:aqi|pm2\.5|pm10)\s+(?:of|is|was|around|=|:)\s*(\d{1,3})\b", re.IGNORECASE
)


class _SingleActionExplanationSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    explanation: str = Field(..., min_length=20, max_length=1200)
    practical_alternatives: List[str] = Field(..., min_length=1, max_length=4)


def _contains_unsafe_advice(text: str, env_ctx: ValidatedEnvironmentContext) -> bool:
    """Reject text recommending unsafe ventilation/exercise during high pollution or inventing data."""
    lowered = text.lower()
    high_pollution = env_ctx.aqi_tier >= 3 or (env_ctx.pm25_ugm3 is not None and env_ctx.pm25_ugm3 >= 55.5)

    if high_pollution:
        for pattern in _UNSAFE_HIGH_AQI_PATTERNS:
            if re.search(pattern, lowered):
                return True

    # Guardrail against fabricated numeric pollution readings when telemetry is missing
    if env_ctx.data_quality == "missing":
        if _INVENTED_NUMBER_PATTERN.search(text):
            return True

    # Guardrail against contradicting real AQI dramatically
    if env_ctx.aqi_value is not None:
        for match in _INVENTED_NUMBER_PATTERN.finditer(text):
            quoted_val = int(match.group(1))
            if "aqi" in match.group(0).lower() and abs(quoted_val - env_ctx.aqi_value) > 15:
                return True

    return False


def _passes_patch_guardrails(
    patch: GeminiRecommendationPatch,
    env_ctx: ValidatedEnvironmentContext,
) -> bool:
    combined = " ".join([patch.description, patch.reasoning, patch.expected_benefit, *patch.instructions])
    return not _contains_unsafe_advice(combined, env_ctx)


async def enrich_plan_with_gemini(
    *,
    plan: ActionPlanResponse,
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    settings: Settings,
    gemini_client: Optional[GeminiClient] = None,
) -> ActionPlanResponse:
    """Optionally enhance plan descriptions and reasoning with validated Gemini output."""
    client = gemini_client or GeminiClient(settings)
    if not client.is_configured:
        return plan

    anon_context = build_anonymized_prompt_context(user_ctx, env_ctx)
    candidates_payload = [
        {
            "rule_id": item.rule_id,
            "title": item.title,
            "category": item.category,
            "priority": item.priority,
            "description": item.description,
            "reasoning": item.reasoning,
            "instructions": item.instructions,
            "expected_benefit": item.expected_benefit,
        }
        for item in plan.recommendations
    ]

    prompt = (
        "Personalize the wording and reasoning for this validated daily action plan without altering priorities, "
        "safety limits, or numerical facts.\n\n"
        f"CONTEXT:\n{json.dumps(anon_context, ensure_ascii=False)}\n\n"
        f"CANDIDATES:\n{json.dumps(candidates_payload, ensure_ascii=False)}"
    )

    parsed = await client.generate_structured_json(
        system_instruction=SYSTEM_INSTRUCTION,
        user_prompt=prompt,
        response_schema=GeminiPlanEnrichmentSchema,
    )
    if not isinstance(parsed, GeminiPlanEnrichmentSchema):
        return plan

    updated = plan.model_copy(deep=True)
    accepted_any = False

    if not _contains_unsafe_advice(parsed.plan_summary, env_ctx):
        updated.plan_summary = parsed.plan_summary
        accepted_any = True

    patch_by_rule = {patch.rule_id: patch for patch in parsed.recommendations}
    for item in updated.recommendations:
        patch = patch_by_rule.get(item.rule_id)
        if patch and _passes_patch_guardrails(patch, env_ctx):
            item.description = patch.description
            item.reasoning = patch.reasoning
            item.instructions = patch.instructions
            item.expected_benefit = patch.expected_benefit
            item.ai_enhanced = True
            accepted_any = True

    if accepted_any:
        updated.ai_provider_status = "gemini_validated"
        updated.ai_model = client.last_used_model

    return updated


def _build_deterministic_alternatives(
    item: RecommendationItem,
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
) -> List[str]:
    """Produce structured practical alternatives tailored to action category and household."""
    if item.category == "transportation":
        return [
            "Combine two weekly trips on public rail/metro instead of peak solo traffic.",
            "Batch local pickups into one continuous trip to avoid cold-start emissions.",
        ]
    if item.category in ("outdoor_activity", "pollution_daily_routine"):
        if env_ctx.aqi_tier >= 3:
            return [
                "Replace outdoor jogging with 20 minutes of indoor mobility or stair intervals.",
                "Defer errands until the cleaner dispersion window and carry an N95 respirator.",
            ]
        return [
            "Choose shaded greenways one block off arterial roads to minimize NO₂ exposure.",
            f"Time walks around {env_ctx.best_window_label or 'mid-afternoon calm-traffic hours'}.",
        ]
    if item.category == "indoor_air":
        if not user_ctx.has_purifier:
            return [
                "Use the kitchen range hood continuously while simmering or frying.",
                "Wipe floors and sills with a damp cloth weekly instead of dry sweeping.",
            ]
        return [
            "Run bedroom HEPA on quiet mode 45 minutes before bedtime with doors closed.",
            "Check intake grilles weekly so airflow stays near rated CADR.",
        ]
    return [
        "Set an evening reminder on high-priority days so household members coordinate.",
        "Track completion in My Plan to calibrate tomorrow's priority balance.",
    ]


async def explain_recommendation(
    *,
    item: RecommendationItem,
    user_ctx: ProcessedUserContext,
    env_ctx: ValidatedEnvironmentContext,
    settings: Settings,
    gemini_client: Optional[GeminiClient] = None,
) -> Tuple[ActionExplanationResponse, str]:
    """Generate a personalized deep explanation and practical alternatives for one action."""
    client = gemini_client or GeminiClient(settings)
    fallback_explanation = (
        f"Why this matters for {user_ctx.location_name}: {item.reasoning} "
        f"Given your {user_ctx.work_study_routine.replace('_', ' ')} routine and "
        f"{'HEPA-filtered home' if user_ctx.has_purifier else 'no-purifier setup'}, "
        f"completing \"{item.title}\" yields {item.expected_benefit.lower()} "
        f"(Data status: {item.data_freshness.label})."
    )
    fallback_alts = _build_deterministic_alternatives(item, user_ctx, env_ctx)

    if not client.is_configured:
        return (
            ActionExplanationResponse(
                action_id=item.id,
                rule_id=item.rule_id,
                ai_provider_status="fallback_deterministic",
                explanation=fallback_explanation,
                practical_alternatives=fallback_alts,
            ),
            "fallback_deterministic",
        )

    anon_context = build_anonymized_prompt_context(user_ctx, env_ctx)
    prompt = (
        "Explain clearly why this specific environmental action fits this household and provide 2–3 practical alternatives.\n\n"
        f"CONTEXT:\n{json.dumps(anon_context, ensure_ascii=False)}\n\n"
        f"ACTION:\n{json.dumps(item.model_dump(mode='json', include={'rule_id', 'title', 'category', 'priority', 'description', 'reasoning', 'expected_benefit'}), ensure_ascii=False)}"
    )

    parsed = await client.generate_structured_json(
        system_instruction=SYSTEM_INSTRUCTION,
        user_prompt=prompt,
        response_schema=_SingleActionExplanationSchema,
        max_output_tokens=900,
    )
    if (
        isinstance(parsed, _SingleActionExplanationSchema)
        and not _contains_unsafe_advice(parsed.explanation, env_ctx)
        and all(not _contains_unsafe_advice(alt, env_ctx) for alt in parsed.practical_alternatives)
    ):
        return (
            ActionExplanationResponse(
                action_id=item.id,
                rule_id=item.rule_id,
                ai_provider_status="gemini_validated",
                ai_model=client.last_used_model,
                explanation=parsed.explanation,
                practical_alternatives=parsed.practical_alternatives,
            ),
            "gemini_validated",
        )

    return (
        ActionExplanationResponse(
            action_id=item.id,
            rule_id=item.rule_id,
            ai_provider_status="fallback_deterministic",
            explanation=fallback_explanation,
            practical_alternatives=fallback_alts,
        ),
        "fallback_deterministic",
    )
