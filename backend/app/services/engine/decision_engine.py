"""Rule-based, context-aware environmental decision engine."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.models.action_plan import (
    ActionPlanResponse,
    CompletionSummary,
    PriorityLevel,
    RecommendationItem,
)
from app.models.environment import EnvironmentalSnapshotResponse
from app.services.engine.context_processor import ProcessedUserContext, build_decision_context
from app.services.engine.decision_rules import (
    CandidateRule,
    evaluate_data_status_candidates,
    evaluate_family_and_weather_candidates,
    evaluate_indoor_candidates,
    evaluate_routine_and_outdoor_candidates,
    evaluate_travel_and_sustainability_candidates,
)
from app.services.engine.env_validator import (
    ValidatedEnvironmentContext,
    evaluate_environmental_context,
)

# Backward-compatible internal alias for tests inspecting rule candidate types
_CandidateRule = CandidateRule


def _score_to_priority(score: int) -> PriorityLevel:
    """Convert numeric candidate score into API priority band."""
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


def _resolve_conflicts_and_score(
    candidates: List[CandidateRule],
    ctx: ProcessedUserContext,
    env: ValidatedEnvironmentContext,
) -> List[CandidateRule]:
    """Enforce safety conflict rules, history-aware score adjustments, and slot coverage."""
    high_pollution = env.aqi_tier >= 3 or (env.pm25_ugm3 is not None and env.pm25_ugm3 >= 55.5)

    filtered: List[CandidateRule] = []
    seen_ids = set()
    for rule in candidates:
        if rule.rule_id in seen_ids:
            continue
        if rule.rule_id == "indoor_clean_window_ventilation" and (
            high_pollution or env.data_quality in ("missing", "stale")
        ):
            continue
        if rule.rule_id in ("commute_long_exposure_shield", "transport_shift_mode_co2_reduction") and ctx.is_wfh:
            continue

        score = rule.base_score
        if (
            env.aqi_value is not None
            and env.aqi_value >= ctx.aqi_alert_threshold
            and rule.category in ("pollution_daily_routine", "outdoor_activity", "family_precautions", "indoor_air")
        ):
            score += 4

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

    selected: List[CandidateRule] = filtered[:5]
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

    candidates: List[CandidateRule] = []
    candidates.extend(evaluate_data_status_candidates(user_ctx, env_ctx))
    candidates.extend(evaluate_routine_and_outdoor_candidates(user_ctx, env_ctx))
    candidates.extend(evaluate_indoor_candidates(user_ctx, env_ctx))
    candidates.extend(evaluate_travel_and_sustainability_candidates(user_ctx, env_ctx))
    candidates.extend(evaluate_family_and_weather_candidates(user_ctx, env_ctx))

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
