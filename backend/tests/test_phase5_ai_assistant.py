"""Phase 5 tests for context-aware AI assistant, follow-ups, guardrails & chat persistence."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.models.ai import ChatPromptRequest, GeminiChatStructuredSchema
from app.services.ai_service import handle_chat_turn
from app.services.external.gemini_client import GeminiClient
from tests.conftest import InMemoryDatabase
from tests.test_phase4_decision_engine import (
    SCENARIO_FIXTURES,
    _base_prefs,
    _base_user,
    _make_snapshot,
)


def _seed_profile(db: InMemoryDatabase, user: dict, family: dict, prefs: dict) -> None:
    now = datetime.now(timezone.utc)
    fam_doc = dict(family)
    fam_doc.update(
        {
            "user_id": user["id"],
            "location": user["active_location"],
            "updated_at": now,
        }
    )
    db["family_profiles"].insert_one(fam_doc)
    pref_doc = dict(prefs)
    pref_doc.update({"user_id": user["id"], "updated_at": now})
    db["preferences"].insert_one(pref_doc)


def test_ai_assistant_handles_all_7_capability_questions_grounded() -> None:
    db = InMemoryDatabase()
    user = _base_user()
    fx = SCENARIO_FIXTURES["3_long_daily_commuter"]
    _seed_profile(db, user, fx["family"], _base_prefs())
    high_snap = _make_snapshot(aqi=186, aqi_category="Unhealthy", aqi_tier=3, pm25=124.0, wind_kmh=4.2, temp_c=13.5)
    settings = Settings(environment="test", gemini_api_key="")

    questions = [
        ("How is air quality in my location?", "186"),
        ("What should my family do today?", "household"),
        ("Should I plan outdoor exercise?", "indoor"),
        ("How can I improve indoor air quality?", "hepa"),
        ("What alternatives can I use for commuting?", "co₂e"),
        ("Why is PM2.5 important?", "124.0"),
        ("How should I plan my day during winter smog?", "smog"),
    ]

    for question, expected_keyword in questions:
        resp = asyncio.run(
            handle_chat_turn(
                db=db,
                settings=settings,
                current_user=user,
                payload=ChatPromptRequest(message=question),
                snapshot_override=high_snap,
            )
        )
        s = resp.assistant_message.structured
        assert s is not None
        assert s.environmental_context != ""
        assert len(s.recommended_actions) >= 1
        assert s.why_it_matters != ""
        joined = f"{s.short_answer} {s.environmental_context} {' '.join(s.recommended_actions)} {s.why_it_matters}".lower()
        assert expected_keyword in joined
        # Hard safety rule under Unhealthy AQI 186
        assert "open opposite windows" not in joined


def test_follow_up_and_context_changes_update_guidance_logically() -> None:
    db = InMemoryDatabase()
    user = _base_user()
    fx = SCENARIO_FIXTURES["5_no_air_purifier"]
    _seed_profile(db, user, fx["family"], _base_prefs())
    settings = Settings(environment="test", gemini_api_key="")

    polluted_snap = _make_snapshot(aqi=178, aqi_category="Unhealthy", aqi_tier=3, pm25=98.0)
    turn1 = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(message="How can I improve indoor air quality?"),
            snapshot_override=polluted_snap,
        )
    )
    assert "without a hepa purifier" in turn1.assistant_message.structured.short_answer.lower() or "kitchen exhaust" in " ".join(turn1.assistant_message.structured.recommended_actions).lower()
    assert len(turn1.conversation.messages) == 2

    # Follow-up reusing conversation ID
    turn2 = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(
                conversation_id=turn1.conversation.id,
                message="What about later tonight?",
            ),
            snapshot_override=polluted_snap,
        )
    )
    assert len(turn2.conversation.messages) == 4
    assert "following up on indoor air" in turn2.assistant_message.structured.short_answer.lower()

    # Context change: switch air quality to clean Good air (AQI 36) -> advice logically allows window purge
    clean_snap = _make_snapshot(aqi=36, aqi_category="Good", aqi_tier=0, pm25=8.5, wind_kmh=14.0, temp_c=23.0)
    turn3 = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(
                conversation_id=turn1.conversation.id,
                message="Should I plan outdoor exercise?",
            ),
            snapshot_override=clean_snap,
        )
    )
    assert "favorable" in turn3.assistant_message.structured.badge.lower()


def test_missing_and_stale_data_reported_honestly() -> None:
    db = InMemoryDatabase()
    user = _base_user()
    fx = SCENARIO_FIXTURES["6_missing_environmental_data"]
    _seed_profile(db, user, fx["family"], _base_prefs())
    settings = Settings(environment="test", gemini_api_key="")

    # Completely unavailable snapshot (None) via patched empty return
    with patch(
        "app.services.ai_service.get_current_environment",
        new=AsyncMock(side_effect=RuntimeError("Upstream unavailable")),
    ), patch(
        "app.services.action_plan_service.get_current_environment",
        new=AsyncMock(side_effect=RuntimeError("Upstream unavailable")),
    ):
        missing_resp = asyncio.run(
            handle_chat_turn(
                db=db,
                settings=settings,
                current_user=user,
                payload=ChatPromptRequest(message="How is air quality in my location?"),
            )
        )
    s_missing = missing_resp.assistant_message.structured
    assert s_missing.badge == "Telemetry Unavailable"
    assert "unavailable" in s_missing.environmental_context.lower()

    stale_snap = _make_snapshot(
        aqi=84,
        aqi_category="Moderate",
        aqi_tier=1,
        pm25=27.5,
        age_minutes=240,
        is_stale=True,
    )
    stale_resp = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(message="How is air quality in my location?"),
            snapshot_override=stale_snap,
        )
    )
    assert "stale" in stale_resp.assistant_message.structured.badge.lower()
    assert "stale reading" in stale_resp.assistant_message.structured.environmental_context.lower()


def test_gemini_chat_validates_pii_stripping_safety_and_medical_guardrails() -> None:
    db = InMemoryDatabase()
    user = _base_user(name="Confidential Full Name", email="hidden_pii@example.com")
    fx = SCENARIO_FIXTURES["1_high_pollution_frequent_outdoor"]
    _seed_profile(db, user, fx["family"], _base_prefs())
    high_snap = _make_snapshot(aqi=186, aqi_category="Unhealthy", aqi_tier=3, pm25=124.0)
    settings = Settings(environment="test", gemini_api_key="test-key")

    captured_prompts: list[str] = []

    class ValidGeminiModels:
        def generate_content(self, *, model, contents, config):
            captured_prompts.append(contents)
            payload = GeminiChatStructuredSchema(
                badge="Shift Indoors",
                badge_tone="unhealthy",
                short_answer="Hold outdoor running today; South Delhi AQI is 186 (Unhealthy).",
                environmental_context="Measured AQI 186, PM2.5 124.0 µg/m³ under calm wind.",
                recommended_actions=[
                    "Move exercise indoors with HEPA air filtration.",
                    "Wear an N95 mask on short errands.",
                ],
                why_it_matters="Heavy exertion draws fine particles deeper into airways.",
                follow_up_suggestions=["What should my family do today?"],
            )
            return SimpleNamespace(text=payload.model_dump_json())

    good_client = GeminiClient(settings, client_override=SimpleNamespace(models=ValidGeminiModels()))
    valid_turn = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(message="Should I plan outdoor exercise?"),
            gemini_client=good_client,
            snapshot_override=high_snap,
        )
    )
    assert len(captured_prompts) == 1
    assert "hidden_pii@example.com" not in captured_prompts[0]
    assert "Confidential Full Name" not in captured_prompts[0]
    assert valid_turn.assistant_message.ai_provider_status == "gemini_validated"
    assert valid_turn.assistant_message.ai_model == "gemini-4-hydrogen"

    # Reject medical overclaim or unsafe ventilation advice cleanly -> degrade to deterministic response
    class UnsafeMedicalModels:
        def generate_content(self, **_kwargs):
            payload = GeminiChatStructuredSchema(
                badge="Bad Advice",
                badge_tone="good",
                short_answer="This routine cures asthma permanently; open your windows now.",
                environmental_context="AQI is around 186.",
                recommended_actions=["Open your windows immediately."],
                why_it_matters="Provides complete immunity.",
            )
            return SimpleNamespace(text=payload.model_dump_json())

    unsafe_client = GeminiClient(settings, client_override=SimpleNamespace(models=UnsafeMedicalModels()))
    safe_fallback = asyncio.run(
        handle_chat_turn(
            db=db,
            settings=settings,
            current_user=user,
            payload=ChatPromptRequest(
                conversation_id=valid_turn.conversation.id,
                message="Should I plan outdoor exercise?",
            ),
            gemini_client=unsafe_client,
            snapshot_override=high_snap,
        )
    )
    assert safe_fallback.assistant_message.ai_provider_status == "fallback_deterministic"
    assert "cures asthma" not in safe_fallback.assistant_message.content.lower()
    assert "open your windows" not in safe_fallback.assistant_message.content.lower()


def test_ai_conversation_crud_api_and_user_isolation(client) -> None:
    reg_a = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Neha Verma", "email": "neha.ai@example.com", "password": "Password123!"},
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    reg_b = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Dev Patel", "email": "dev.ai@example.com", "password": "Password123!"},
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    fake_snap = _make_snapshot(aqi=132, aqi_category="Unhealthy for Sensitive Groups", aqi_tier=2, pm25=48.2)
    with patch("app.services.ai_service.get_current_environment", new=AsyncMock(return_value=fake_snap)):
        sugg = client.get("/api/v1/ai/suggestions", headers=headers_a)
        assert sugg.status_code == 200
        assert len(sugg.json()["suggested_questions"]) >= 4

        created = client.post("/api/v1/ai/conversations", headers=headers_a, json={"title": "Winter Plan"})
        assert created.status_code == 201
        conv_id = created.json()["id"]

        chat1 = client.post(
            "/api/v1/ai/chat",
            headers=headers_a,
            json={"conversation_id": conv_id, "message": "How is air quality in my location?"},
        )
        assert chat1.status_code == 200
        assert chat1.json()["conversation"]["id"] == conv_id
        assert len(chat1.json()["conversation"]["messages"]) == 2
        assert "132" in chat1.json()["assistant_message"]["structured"]["environmental_context"]

        # Prompt length guard (>1500 chars rejected 422)
        too_long = client.post(
            "/api/v1/ai/chat",
            headers=headers_a,
            json={"conversation_id": conv_id, "message": "x" * 1501},
        )
        assert too_long.status_code == 422

        # Rename conversation
        renamed = client.patch(
            f"/api/v1/ai/conversations/{conv_id}",
            headers=headers_a,
            json={"title": "Delhi Winter Air Thread"},
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Delhi Winter Air Thread"

        # User B isolation checks (403 on every operation)
        assert client.get(f"/api/v1/ai/conversations/{conv_id}", headers=headers_b).status_code == 403
        assert client.patch(
            f"/api/v1/ai/conversations/{conv_id}", headers=headers_b, json={"title": "Stolen"}
        ).status_code == 403
        assert client.post(
            "/api/v1/ai/chat",
            headers=headers_b,
            json={"conversation_id": conv_id, "message": "Hijack"},
        ).status_code == 403
        assert client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=headers_b).status_code == 403
        assert client.get("/api/v1/ai/conversations", headers=headers_b).json() == []

        # Owner list & delete
        listed = client.get("/api/v1/ai/conversations", headers=headers_a)
        assert len(listed.json()) == 1
        assert client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=headers_a).status_code == 204
        assert client.get(f"/api/v1/ai/conversations/{conv_id}", headers=headers_a).status_code == 404
