"""Daily action plan persistence, history retrieval, completion tracking & AI explanation orchestration."""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import status
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.action_plan import (
    ActionExplanationResponse,
    ActionPlanHistoryItem,
    ActionPlanResponse,
    ActionStatus,
    CompletionSummary,
    DataFreshnessInfo,
    RecommendationItem,
    SupportingEnvironmentInfo,
)
from app.models.auth import LocationInfo
from app.models.environment import EnvironmentalSnapshotResponse
from app.services.engine.context_processor import build_decision_context
from app.services.engine.decision_engine import (
    compute_completion_summary,
    generate_action_plan,
)
from app.services.engine.env_validator import ValidatedEnvironmentContext
from app.services.engine.recommendation_explainer import (
    enrich_plan_with_gemini,
    explain_recommendation,
)
from app.services.environment_service import get_current_environment
from app.services.external.gemini_client import GeminiClient
from app.services.profile_service import ensure_starter_family_and_preferences

logger = logging.getLogger(__name__)


def build_location_key(location_name: str, lat: float, lon: float) -> str:
    """Create stable location key scoping daily plans per zone and coordinates."""
    slug = "_".join(location_name.lower().split())[:40] or "zone"
    return f"{round(lat, 2):.2f}_{round(lon, 2):.2f}_{slug}"


def _serialize_plan_doc(doc: dict) -> ActionPlanResponse:
    recs = [RecommendationItem(**item) for item in doc.get("recommendations", [])]
    return ActionPlanResponse(
        id=str(doc.get("id") or doc["_id"]),
        user_id=str(doc["user_id"]),
        plan_date=doc["plan_date"],
        location_key=doc["location_key"],
        location_name=doc["location_name"],
        plan_summary=doc["plan_summary"],
        ai_provider_status=doc.get("ai_provider_status", "fallback_deterministic"),
        data_freshness=DataFreshnessInfo(**doc["data_freshness"]),
        supporting_environmental_info=SupportingEnvironmentInfo(**doc["supporting_environmental_info"]),
        context_highlights=list(doc.get("context_highlights", [])),
        recommendations=recs,
        completion_summary=CompletionSummary(**doc["completion_summary"]),
        generated_at=doc["generated_at"],
        updated_at=doc["updated_at"],
    )


def _load_previous_rule_outcomes(db: Database, user_id: str, today_str: str) -> Dict[str, List[str]]:
    """Collect recently completed and skipped rule IDs from prior action plans."""
    completed: set[str] = set()
    skipped: set[str] = set()
    cursor = db["action_plans"].find({"user_id": user_id}).sort("plan_date", -1).limit(5)
    for doc in cursor:
        if doc.get("plan_date") == today_str:
            continue
        for item in doc.get("recommendations", []):
            rule_id = item.get("rule_id")
            if not rule_id:
                continue
            if item.get("status") == "completed":
                completed.add(rule_id)
            elif item.get("status") == "skipped":
                skipped.add(rule_id)
    return {"completed": sorted(completed), "skipped": sorted(skipped)}


def _env_ctx_from_plan_doc(doc: dict) -> ValidatedEnvironmentContext:
    """Reconstruct validated environmental context safely from a stored plan document."""
    supporting = SupportingEnvironmentInfo(**doc.get("supporting_environmental_info", {}))
    freshness = DataFreshnessInfo(**doc.get("data_freshness", {"status": "missing", "label": "Unavailable"}))
    wind = supporting.wind_speed_kmh
    pm25 = supporting.pm25_ugm3
    temp = supporting.temperature_c
    precip = float(supporting.precipitation_mm or 0.0)
    stagnation = bool((wind is not None and wind < 8.0) and (supporting.aqi_tier >= 2 or (pm25 is not None and pm25 >= 35.5)))
    return ValidatedEnvironmentContext(
        data_quality=freshness.status,
        freshness=freshness,
        supporting_info=supporting,
        aqi_value=supporting.aqi_value,
        aqi_tier=supporting.aqi_tier,
        aqi_category=supporting.aqi_category,
        dominant_pollutant=supporting.dominant_pollutant,
        pm25_ugm3=pm25,
        pm10_ugm3=supporting.pm10_ugm3,
        temperature_c=temp,
        humidity_pct=supporting.humidity_pct,
        wind_speed_kmh=wind,
        wind_compass=supporting.wind_compass,
        precipitation_mm=precip,
        stagnation_risk=stagnation,
        is_rainy=precip >= 0.5,
        is_cold_inversion_risk=bool(temp is not None and temp <= 16.0 and stagnation),
        best_window_label=None,
    )


async def get_or_create_today_plan(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    force_refresh: bool = False,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    location_name: Optional[str] = None,
    gemini_client: Optional[GeminiClient] = None,
    snapshot_override: Optional[EnvironmentalSnapshotResponse] = None,
) -> ActionPlanResponse:
    """Retrieve today's persisted plan for the user/location or generate & persist a fresh one."""
    user_id = str(current_user.get("id") or current_user.get("_id"))
    active_loc = current_user.get("active_location") or {}
    resolved_lat = lat if lat is not None else float(active_loc.get("lat", 28.5494))
    resolved_lon = lon if lon is not None else float(active_loc.get("lon", 77.2001))
    resolved_name = location_name or active_loc.get("name") or "South Delhi · Hauz Khas"

    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    loc_key = build_location_key(resolved_name, resolved_lat, resolved_lon)

    existing_doc = db["action_plans"].find_one(
        {"user_id": user_id, "plan_date": today_str, "location_key": loc_key}
    )
    existing_status = str((existing_doc or {}).get("data_freshness", {}).get("status") or "")
    existing_temp = (existing_doc or {}).get("supporting_environmental_info", {}).get("temperature_c")
    needs_recovery_check = existing_doc is not None and not force_refresh and (
        existing_status == "missing" or (existing_status == "partial" and existing_temp is None)
    )
    if existing_doc is not None and not force_refresh and not needs_recovery_check:
        return _serialize_plan_doc(existing_doc)

    # Preserve completed/skipped rule statuses when refreshing today's plan
    preserved_statuses: Dict[str, tuple[ActionStatus, Optional[datetime], Optional[str], List[str], Optional[str]]] = {}
    if existing_doc is not None:
        for old_item in existing_doc.get("recommendations", []):
            if old_item.get("rule_id"):
                preserved_statuses[old_item["rule_id"]] = (
                    old_item.get("status", "pending"),
                    old_item.get("completed_at"),
                    old_item.get("ai_explanation"),
                    list(old_item.get("practical_alternatives") or []),
                    old_item.get("ai_model"),
                )

    loc_obj = LocationInfo(
        name=resolved_name,
        city=str(active_loc.get("city") or resolved_name),
        country=str(active_loc.get("country") or ""),
        lat=resolved_lat,
        lon=resolved_lon,
    )
    family_doc, pref_doc = ensure_starter_family_and_preferences(db, user_id, loc_obj, now=now)
    previous_actions = _load_previous_rule_outcomes(db, user_id, today_str)

    snapshot: Optional[EnvironmentalSnapshotResponse] = snapshot_override
    if snapshot is None:
        try:
            snapshot = await get_current_environment(
                db=db,
                settings=settings,
                lat=resolved_lat,
                lon=resolved_lon,
                location_name=resolved_name,
                force_refresh=force_refresh,
            )
        except Exception as exc:
            logger.warning("Environmental fetch failed while generating action plan: %s", exc.__class__.__name__)
            snapshot = None

    # If auto-checking a previously degraded daily plan and telemetry has not recovered yet, keep existing plan
    if needs_recovery_check and existing_doc is not None:
        recovered_aqi = snapshot is not None and snapshot.aqi.value is not None
        recovered_weather = snapshot is not None and snapshot.weather.is_available
        improved = (existing_status == "missing" and recovered_aqi) or (
            existing_status == "partial" and existing_temp is None and recovered_weather
        )
        if not improved:
            return _serialize_plan_doc(existing_doc)

    effective_user = dict(current_user)
    effective_user["active_location"] = loc_obj.model_dump()

    plan, user_ctx, env_ctx = generate_action_plan(
        user=effective_user,
        family_profile=family_doc,
        preferences=pref_doc,
        snapshot=snapshot,
        previous_actions=previous_actions,
        plan_date=today_str,
        location_key=loc_key,
    )

    plan = await enrich_plan_with_gemini(
        plan=plan,
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        settings=settings,
        gemini_client=gemini_client,
    )

    # Re-apply any same-day completion status or cached AI explanation for matching rules
    if preserved_statuses:
        for item in plan.recommendations:
            if item.rule_id in preserved_statuses:
                prev_status, prev_completed_at, prev_expl, prev_alts, prev_model = preserved_statuses[item.rule_id]
                item.status = prev_status
                item.completed_at = prev_completed_at
                if item.ai_explanation is None and prev_expl is not None:
                    item.ai_explanation = prev_expl
                if not item.practical_alternatives and prev_alts:
                    item.practical_alternatives = prev_alts
                if item.ai_model is None and prev_model is not None:
                    item.ai_model = prev_model
        plan.completion_summary = compute_completion_summary(plan.recommendations)

    if existing_doc is not None and existing_doc.get("id"):
        plan.id = str(existing_doc["id"])

    payload = plan.model_dump(mode="python")
    if existing_doc is not None:
        db["action_plans"].update_one(
            {"user_id": user_id, "plan_date": today_str, "location_key": loc_key},
            {"$set": payload},
        )
    else:
        db["action_plans"].insert_one(payload)

    return plan


def _get_owned_plan_doc(db: Database, user_id: str, plan_id: str) -> dict:
    """Fetch a plan by ID enforcing strict ownership isolation."""
    doc = db["action_plans"].find_one({"id": plan_id})
    if doc is None:
        raise AervanaException(
            code="ACTION_PLAN_NOT_FOUND",
            message="Requested action plan could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if str(doc.get("user_id")) != user_id:
        raise AervanaException(
            code="FORBIDDEN_RESOURCE_ACCESS",
            message="You do not have permission to access another user's action plan.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return doc


def update_action_status(
    *,
    db: Database,
    user_id: str,
    plan_id: str,
    action_id: str,
    new_status: ActionStatus,
) -> ActionPlanResponse:
    """Persist pending/completed/skipped state for one action item and recompute progress."""
    doc = _get_owned_plan_doc(db, user_id, plan_id)
    now = datetime.now(timezone.utc)
    recommendations = [RecommendationItem(**item) for item in doc.get("recommendations", [])]

    target: Optional[RecommendationItem] = None
    for item in recommendations:
        if item.id == action_id:
            target = item
            break

    if target is None:
        raise AervanaException(
            code="ACTION_ITEM_NOT_FOUND",
            message="Requested recommendation item does not exist in this plan.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    target.status = new_status
    target.completed_at = now if new_status == "completed" else None

    summary = compute_completion_summary(recommendations)
    serialized_recs = [item.model_dump(mode="python") for item in recommendations]
    serialized_summary = summary.model_dump(mode="python")

    db["action_plans"].update_one(
        {"id": plan_id, "user_id": user_id},
        {
            "$set": {
                "recommendations": serialized_recs,
                "completion_summary": serialized_summary,
                "updated_at": now,
            }
        },
    )

    doc["recommendations"] = serialized_recs
    doc["completion_summary"] = serialized_summary
    doc["updated_at"] = now
    return _serialize_plan_doc(doc)


async def generate_action_explanation(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    plan_id: str,
    action_id: str,
    gemini_client: Optional[GeminiClient] = None,
) -> ActionExplanationResponse:
    """Generate and persist a deep contextual explanation for one recommendation."""
    user_id = str(current_user.get("id") or current_user.get("_id"))
    doc = _get_owned_plan_doc(db, user_id, plan_id)

    recommendations = [RecommendationItem(**item) for item in doc.get("recommendations", [])]
    target: Optional[RecommendationItem] = None
    for item in recommendations:
        if item.id == action_id:
            target = item
            break

    if target is None:
        raise AervanaException(
            code="ACTION_ITEM_NOT_FOUND",
            message="Requested recommendation item does not exist in this plan.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    active_loc = current_user.get("active_location") or {}
    loc_obj = LocationInfo(
        name=str(active_loc.get("name") or doc.get("location_name") or "Selected Zone"),
        city=str(active_loc.get("city") or doc.get("location_name") or "Selected Zone"),
        country=str(active_loc.get("country") or ""),
        lat=float(active_loc.get("lat", 28.5494)),
        lon=float(active_loc.get("lon", 77.2001)),
    )
    family_doc, pref_doc = ensure_starter_family_and_preferences(db, user_id, loc_obj)
    env_ctx = _env_ctx_from_plan_doc(doc)
    user_ctx = build_decision_context(
        user=current_user,
        family_profile=family_doc,
        preferences=pref_doc,
        env_ctx=env_ctx,
    )

    explanation_resp, _provider = await explain_recommendation(
        item=target,
        user_ctx=user_ctx,
        env_ctx=env_ctx,
        settings=settings,
        gemini_client=gemini_client,
    )

    target.ai_explanation = explanation_resp.explanation
    target.practical_alternatives = list(explanation_resp.practical_alternatives or [])
    if explanation_resp.ai_provider_status == "gemini_validated":
        target.ai_enhanced = True
        target.ai_model = explanation_resp.ai_model

    now = datetime.now(timezone.utc)
    db["action_plans"].update_one(
        {"id": plan_id, "user_id": user_id},
        {
            "$set": {
                "recommendations": [item.model_dump(mode="python") for item in recommendations],
                "updated_at": now,
            }
        },
    )
    return explanation_resp


def list_action_plan_history(
    *,
    db: Database,
    user_id: str,
    limit: int = 14,
) -> List[ActionPlanHistoryItem]:
    """Return user's chronological daily action plan history (strictly scoped to user_id)."""
    cursor = (
        db["action_plans"]
        .find({"user_id": user_id}, {"recommendations": 0})
        .sort("plan_date", -1)
        .limit(limit)
    )
    results: List[ActionPlanHistoryItem] = []
    for doc in cursor:
        supporting = doc.get("supporting_environmental_info") or {}
        results.append(
            ActionPlanHistoryItem(
                id=str(doc.get("id") or doc["_id"]),
                plan_date=doc["plan_date"],
                location_name=doc["location_name"],
                aqi_value=supporting.get("aqi_value"),
                aqi_category=supporting.get("aqi_category", "Unavailable"),
                completion_summary=CompletionSummary(**doc["completion_summary"]),
                generated_at=doc["generated_at"],
            )
        )
    return results
