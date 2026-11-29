"""Context-aware conversational AI assistant grounded in live telemetry, rules & history."""

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import status
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.ai import (
    AiProviderStatus,
    AiStructuredResponse,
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
from app.services.ai_fallbacks import (
    build_deterministic_reply,
    build_grounded_chat_prompt,
    detect_question_topic,
)
from app.services.engine.context_processor import ProcessedUserContext, build_decision_context
from app.services.engine.env_validator import (
    ValidatedEnvironmentContext,
    evaluate_environmental_context,
)
from app.services.engine.recommendation_explainer import _contains_unsafe_advice
from app.services.environment_service import get_current_environment
from app.services.external.gemini_client import GeminiClient
from app.services.profile_service import ensure_starter_family_and_preferences

logger = logging.getLogger(__name__)

# Backward-compatible aliases used in unit tests
_build_deterministic_reply = build_deterministic_reply
_detect_question_topic = detect_question_topic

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

    if env_ctx.data_quality == "missing":
        if any(phrase in lowered for phrase in ("air is good today", "air quality is good", "safe to exercise outdoors freely")):
            return False

    return True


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
        except Exception as exc:
            logger.warning("Environmental snapshot unavailable during AI turn: %s", exc.__class__.__name__)
            snapshot = None

    env_ctx = evaluate_environmental_context(snapshot)

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    loc_key = build_location_key(resolved_name, resolved_lat, resolved_lon)
    existing_plan = db["action_plans"].find_one(
        {"user_id": user_id, "plan_date": today_str, "location_key": loc_key}
    )
    if existing_plan is None:
        try:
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
        except Exception as exc:
            logger.warning("Starter action plan hydration skipped during AI context load: %s", exc.__class__.__name__)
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
    """Convert stored MongoDB conversation document into typed API response."""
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
    """Fetch conversation by ID verifying strict user ownership."""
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
    """List recent conversation threads belonging to the authenticated user."""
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
    """Create and persist a blank AI assistant thread scoped to user's active zone."""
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
    """Load full messages and refreshed context suggestions for one owned conversation."""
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
    """Update title on an owned AI assistant thread."""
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
    """Permanently delete an owned AI conversation thread."""
    _get_owned_conversation(db, user_id, conversation_id)
    db["ai_conversations"].delete_one({"id": conversation_id, "user_id": user_id})


async def get_contextual_suggestions(
    *,
    db: Database,
    settings: Settings,
    current_user: dict,
    snapshot_override: Optional[EnvironmentalSnapshotResponse] = None,
) -> SuggestedQuestionsResponse:
    """Compute context-prioritized starter prompts without starting a conversation."""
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

    fallback_structured = build_deterministic_reply(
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
        prompt = build_grounded_chat_prompt(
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
