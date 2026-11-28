"""Phase 4 unit and integration tests for decision engine, Gemini guardrails & My Plan API."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import Settings
from app.models.action_plan import GeminiPlanEnrichmentSchema
from app.models.environment import (
    AirQualityTrendPoint,
    AqiSummary,
    EnvironmentalSnapshotResponse,
    PollutantReading,
    SourceDiagnostics,
    WeatherHourlyPoint,
    WeatherSummary,
)
from app.services.engine.decision_engine import generate_action_plan
from app.services.engine.recommendation_explainer import (
    enrich_plan_with_gemini,
    explain_recommendation,
)
from app.services.external.gemini_client import GeminiClient


def _make_snapshot(
    *,
    aqi: int | None = 186,
    aqi_category: str = "Unhealthy",
    aqi_tier: int = 3,
    pm25: float | None = 124.0,
    pm10: float | None = 165.0,
    wind_kmh: float = 5.2,
    temp_c: float = 14.5,
    precip_mm: float = 0.0,
    age_minutes: int = 10,
    is_stale: bool = False,
) -> EnvironmentalSnapshotResponse:
    now = datetime.now(timezone.utc)
    fetched = now - timedelta(minutes=age_minutes)
    pollutants = []
    if pm25 is not None:
        pollutants.append(
            PollutantReading(
                parameter="pm25",
                display_name="PM2.5",
                value=pm25,
                unit="µg/m³",
                sub_index_aqi=aqi,
                category=aqi_category,
                severity="moderate",
                is_available=True,
                is_stale=is_stale,
                measured_at=fetched,
                freshness_minutes=age_minutes,
                source="OpenAQ Test Station",
                source_type="station_measured",
                description="Fine PM2.5",
            )
        )
    if pm10 is not None:
        pollutants.append(
            PollutantReading(
                parameter="pm10",
                display_name="PM10",
                value=pm10,
                unit="µg/m³",
                sub_index_aqi=106,
                category="Unhealthy for Sensitive Groups",
                severity="moderate",
                is_available=True,
                is_stale=is_stale,
                measured_at=fetched,
                freshness_minutes=age_minutes,
                source="OpenAQ Test Station",
                source_type="station_measured",
                description="Coarse PM10",
            )
        )
    # Add two more gaseous pollutants to simulate full live coverage unless testing missing/partial
    if pm25 is not None:
        for param, label, val in [("no2", "NO₂", 42.0), ("o3", "O₃", 58.0)]:
            pollutants.append(
                PollutantReading(
                    parameter=param,
                    display_name=label,
                    value=val,
                    unit="µg/m³",
                    sub_index_aqi=45,
                    category="Good",
                    severity="good",
                    is_available=True,
                    is_stale=is_stale,
                    measured_at=fetched,
                    freshness_minutes=age_minutes,
                    source="Open-Meteo CAMS",
                    source_type="regional_model",
                    description=label,
                )
            )

    return EnvironmentalSnapshotResponse(
        location_key="28.55_77.20",
        location_name="South Delhi · Hauz Khas",
        lat=28.5494,
        lon=77.2001,
        aqi=AqiSummary(
            standard="US EPA",
            value=aqi,
            category=aqi_category,
            severity="moderate",
            tier=aqi_tier,
            dominant_pollutant="pm25" if pm25 is not None else None,
            guidance="Test health guidance",
        ),
        pollutants=pollutants,
        weather=WeatherSummary(
            temperature_c=temp_c,
            humidity_pct=62,
            wind_speed_kmh=wind_kmh,
            wind_direction_deg=310,
            wind_compass="NW",
            precipitation_mm=precip_mm,
            weather_label="Hazy mist" if wind_kmh < 8 else "Breezy",
            source="Open-Meteo",
            is_available=True,
            measured_at=fetched,
            hourly_forecast=[
                WeatherHourlyPoint(
                    timestamp=now + timedelta(hours=3),
                    temperature_c=temp_c + 3,
                    wind_speed_kmh=max(wind_kmh + 4.0, 12.0),
                    precipitation_mm=0.0,
                )
            ],
        ),
        stations=[],
        trend_24h=[
            AirQualityTrendPoint(
                timestamp=now - timedelta(hours=4),
                label="14:00",
                pm25=max(10.0, (pm25 or 30.0) - 25.0),
                pm10=pm10,
                no2=35.0,
                o3=48.0,
            )
        ],
        trend_7d=[],
        diagnostics=SourceDiagnostics(
            openaq_status="ok",
            openaq_message="Station telemetry loaded.",
            openmeteo_aq_status="ok",
            openmeteo_weather_status="ok",
            fetched_at=fetched,
            expires_at=now + timedelta(minutes=20),
            cache_hit=False,
            is_stale=is_stale,
            attributions=["OpenAQ v3", "Open-Meteo CAMS"],
        ),
    )


def _base_user(name: str = "Aarav Sharma", email: str = "aarav.private@example.com") -> dict:
    return {
        "id": "user_fixture_1",
        "full_name": name,
        "email": email,
        "active_location": {
            "name": "South Delhi · Hauz Khas",
            "city": "New Delhi",
            "country": "India",
            "lat": 28.5494,
            "lon": 77.2001,
        },
    }


def _base_prefs(**overrides) -> dict:
    prefs = {
        "temperature_unit": "celsius",
        "aqi_standard": "US_EPA",
        "aqi_alert_threshold": 101,
        "notifications_enabled": True,
        "privacy_minimal_mode": True,
    }
    prefs.update(overrides)
    return prefs


SCENARIO_FIXTURES = {
    "1_high_pollution_frequent_outdoor": {
        "family": {
            "family_size": 2,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "hybrid",
            "daily_commute": {"distance_km": 10.0, "days_per_week": 3, "time_window": "morning_peak"},
            "transportation_preference": "metro_transit",
            "outdoor_activity_habits": ["morning_walk", "outdoor_fitness"],
            "indoor_air_purifier": {"available": True, "purifier_count": 1, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["low_carbon_commute"],
        },
        "snapshot_kwargs": {"aqi": 186, "aqi_category": "Unhealthy", "aqi_tier": 3, "pm25": 124.0},
    },
    "2_wfh_user": {
        "family": {
            "family_size": 1,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "remote",
            "daily_commute": {"distance_km": 2.0, "days_per_week": 0, "time_window": "flexible"},
            "transportation_preference": "bicycle_walk",
            "outdoor_activity_habits": ["evening_walk"],
            "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["energy_efficiency"],
        },
        "snapshot_kwargs": {"aqi": 44, "aqi_category": "Good", "aqi_tier": 0, "pm25": 10.5, "wind_kmh": 14.0, "temp_c": 24.0},
    },
    "3_long_daily_commuter": {
        "family": {
            "family_size": 2,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "office",
            "daily_commute": {"distance_km": 28.0, "days_per_week": 5, "time_window": "morning_peak"},
            "transportation_preference": "petrol_car",
            "outdoor_activity_habits": ["weekend_only"],
            "indoor_air_purifier": {"available": True, "purifier_count": 1, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["low_carbon_commute"],
        },
        "snapshot_kwargs": {"aqi": 118, "aqi_category": "Unhealthy for Sensitive Groups", "aqi_tier": 2, "pm25": 42.5},
    },
    "4_multi_age_sensitive_family": {
        "family": {
            "family_size": 5,
            "age_groups": ["infants_toddlers", "children", "adults", "older_adults", "sensitive_respiratory"],
            "home_type": "villa",
            "work_study_routine": "hybrid",
            "daily_commute": {"distance_km": 12.0, "days_per_week": 4, "time_window": "morning_peak"},
            "transportation_preference": "carpool",
            "outdoor_activity_habits": ["children_outdoor_play"],
            "indoor_air_purifier": {"available": True, "purifier_count": 2, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["low_carbon_commute", "plastic_reduction"],
        },
        "snapshot_kwargs": {"aqi": 162, "aqi_category": "Unhealthy", "aqi_tier": 3, "pm25": 76.0},
    },
    "5_no_air_purifier": {
        "family": {
            "family_size": 3,
            "age_groups": ["adults", "children"],
            "home_type": "apartment",
            "work_study_routine": "hybrid",
            "daily_commute": {"distance_km": 8.0, "days_per_week": 3, "time_window": "midday"},
            "transportation_preference": "metro_transit",
            "outdoor_activity_habits": ["morning_walk"],
            "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["plastic_reduction"],
        },
        "snapshot_kwargs": {"aqi": 158, "aqi_category": "Unhealthy", "aqi_tier": 3, "pm25": 68.0},
    },
    "6_missing_environmental_data": {
        "family": {
            "family_size": 2,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "office",
            "daily_commute": {"distance_km": 10.0, "days_per_week": 4, "time_window": "morning_peak"},
            "transportation_preference": "petrol_car",
            "outdoor_activity_habits": ["morning_walk"],
            "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["energy_efficiency"],
        },
        "snapshot": None,
    },
    "7_stale_environmental_data": {
        "family": {
            "family_size": 2,
            "age_groups": ["adults"],
            "home_type": "apartment",
            "work_study_routine": "hybrid",
            "daily_commute": {"distance_km": 10.0, "days_per_week": 4, "time_window": "morning_peak"},
            "transportation_preference": "electric_vehicle",
            "outdoor_activity_habits": ["outdoor_fitness"],
            "indoor_air_purifier": {"available": True, "purifier_count": 1, "has_kitchen_exhaust": True},
            "sustainability_preferences": ["energy_efficiency"],
        },
        "snapshot_kwargs": {
            "aqi": 82,
            "aqi_category": "Moderate",
            "aqi_tier": 1,
            "pm25": 26.8,
            "age_minutes": 260,
            "is_stale": True,
        },
    },
    "8_transport_cyclist_vs_driver": {
        "family": {
            "family_size": 1,
            "age_groups": ["adults"],
            "home_type": "studio",
            "work_study_routine": "office",
            "daily_commute": {"distance_km": 16.0, "days_per_week": 5, "time_window": "morning_peak"},
            "transportation_preference": "bicycle_walk",
            "outdoor_activity_habits": ["outdoor_fitness"],
            "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": False},
            "sustainability_preferences": ["low_carbon_commute"],
        },
        "snapshot_kwargs": {"aqi": 72, "aqi_category": "Moderate", "aqi_tier": 1, "pm25": 22.0, "wind_kmh": 11.0, "temp_c": 22.0},
    },
}


def test_scenario_1_high_pollution_frequent_outdoor_safety_guard() -> None:
    fx = SCENARIO_FIXTURES["1_high_pollution_frequent_outdoor"]
    plan, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    rule_ids = {r.rule_id for r in plan.recommendations}
    assert "outdoor_high_aqi_move_indoors" in rule_ids
    assert "routine_n95_mask_high_pollution" in rule_ids
    assert "indoor_seal_windows_during_spike" in rule_ids
    # Safety conflict rule: never advise open-window cross ventilation at Unhealthy AQI
    assert "indoor_clean_window_ventilation" not in rule_ids

    top_item = plan.recommendations[0]
    assert top_item.priority == "high"
    assert top_item.supporting_environmental_info.aqi_value == 186
    assert top_item.data_freshness.status == "live"
    assert len(top_item.instructions) >= 2
    assert len(top_item.relevant_context) >= 1


def test_scenario_2_wfh_suppresses_commute_and_enables_desk_hygiene() -> None:
    fx = SCENARIO_FIXTURES["2_wfh_user"]
    plan, ctx, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    assert ctx.is_wfh is True
    rule_ids = {r.rule_id for r in plan.recommendations}
    assert "wfh_desk_air_focus_hygiene" in rule_ids
    assert "indoor_clean_window_ventilation" in rule_ids
    assert "commute_long_exposure_shield" not in rule_ids
    assert "transport_shift_mode_co2_reduction" not in rule_ids


def test_scenario_3_long_daily_commuter_with_co2_math() -> None:
    fx = SCENARIO_FIXTURES["3_long_daily_commuter"]
    plan, ctx, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    assert ctx.is_long_commuter is True
    rule_ids = {r.rule_id: r for r in plan.recommendations}
    assert "commute_long_exposure_shield" in rule_ids
    assert "transport_shift_mode_co2_reduction" in rule_ids
    # 28 km * (0.192 - 0.035) = 4.40 kg CO2 saved/day
    assert rule_ids["transport_shift_mode_co2_reduction"].estimated_co2_saved_kg == pytest.approx(4.4, abs=0.05)


def test_scenario_4_multi_age_sensitive_family_precautions() -> None:
    fx = SCENARIO_FIXTURES["4_multi_age_sensitive_family"]
    plan, ctx, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    assert ctx.has_sensitive_members is True
    family_rules = [r for r in plan.recommendations if r.category == "family_precautions"]
    assert len(family_rules) == 1
    fam = family_rules[0]
    assert fam.priority == "high"
    joined = " ".join(fam.instructions + [fam.description]).lower()
    assert "children" in joined or "inhaler" in joined or "older" in joined


def test_scenario_5_no_purifier_vs_purifier_context_change() -> None:
    no_purifier = SCENARIO_FIXTURES["5_no_air_purifier"]
    plan_no, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=no_purifier["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**no_purifier["snapshot_kwargs"]),
    )
    with_purifier_family = dict(no_purifier["family"])
    with_purifier_family["indoor_air_purifier"] = {"available": True, "purifier_count": 2, "has_kitchen_exhaust": True}
    plan_yes, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=with_purifier_family,
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**no_purifier["snapshot_kwargs"]),
    )
    no_ids = {r.rule_id for r in plan_no.recommendations}
    yes_ids = {r.rule_id for r in plan_yes.recommendations}
    assert "indoor_no_purifier_source_control" in no_ids
    assert "indoor_hepa_schedule_optimization" not in no_ids
    assert "indoor_hepa_schedule_optimization" in yes_ids
    assert "indoor_no_purifier_source_control" not in yes_ids


def test_scenario_6_missing_environmental_data_is_conservative() -> None:
    fx = SCENARIO_FIXTURES["6_missing_environmental_data"]
    plan, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=None,
    )
    assert plan.data_freshness.status == "missing"
    assert plan.supporting_environmental_info.aqi_value is None
    rule_ids = {r.rule_id for r in plan.recommendations}
    assert "data_missing_conservative_guard" in rule_ids
    assert "indoor_clean_window_ventilation" not in rule_ids


def test_scenario_7_stale_environmental_data_flags_freshness() -> None:
    fx = SCENARIO_FIXTURES["7_stale_environmental_data"]
    plan, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    assert plan.data_freshness.status == "stale"
    assert plan.data_freshness.is_stale is True
    assert "stale reading" in plan.data_freshness.label.lower()
    rule_ids = {r.rule_id for r in plan.recommendations}
    assert "data_stale_verify_before_exertion" in rule_ids


def test_scenario_8_different_transportation_preferences_adapt() -> None:
    cyclist_fx = SCENARIO_FIXTURES["8_transport_cyclist_vs_driver"]
    snap = _make_snapshot(**cyclist_fx["snapshot_kwargs"])
    plan_cycle, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=cyclist_fx["family"],
        preferences=_base_prefs(),
        snapshot=snap,
    )
    driver_family = dict(cyclist_fx["family"])
    driver_family["transportation_preference"] = "diesel_car"
    plan_diesel, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=driver_family,
        preferences=_base_prefs(),
        snapshot=snap,
    )
    cycle_ids = {r.rule_id for r in plan_cycle.recommendations}
    diesel_ids = {r.rule_id for r in plan_diesel.recommendations}
    assert "transport_active_transit_route_optimize" in cycle_ids
    assert "transport_shift_mode_co2_reduction" in diesel_ids


def test_coverage_slots_activity_groups_and_history_scoring() -> None:
    fx = SCENARIO_FIXTURES["1_high_pollution_frequent_outdoor"]
    snap = _make_snapshot(**fx["snapshot_kwargs"])
    baseline_plan, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=snap,
    )
    slots = {r.time_slot for r in baseline_plan.recommendations}
    groups = {r.activity_group for r in baseline_plan.recommendations}
    assert {"morning", "afternoon", "evening"}.issubset(slots)
    assert {"indoor", "outdoor", "travel", "sustainability"}.issubset(groups)

    # Skipping non-safety sustainability item reduces its score on subsequent generation
    history_plan, _, _ = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=snap,
        previous_actions={"skipped": ["sustainability_zero_waste_reuse"], "completed": ["outdoor_high_aqi_move_indoors"]},
    )
    base_map = {r.rule_id: r.priority_score for r in baseline_plan.recommendations}
    hist_map = {r.rule_id: r.priority_score for r in history_plan.recommendations}
    if "sustainability_zero_waste_reuse" in base_map and "sustainability_zero_waste_reuse" in hist_map:
        assert hist_map["sustainability_zero_waste_reuse"] < base_map["sustainability_zero_waste_reuse"]


def test_gemini_validation_pii_stripping_and_safety_guardrails() -> None:
    fx = SCENARIO_FIXTURES["1_high_pollution_frequent_outdoor"]
    plan, user_ctx, env_ctx = generate_action_plan(
        user=_base_user(name="Secret Full Name", email="secret_user_email@domain.com"),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )
    captured_prompts: list[str] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured_prompts.append(contents)
            # First recommendation tries UNSAFE open window advice; second recommendation is safe
            payload = GeminiPlanEnrichmentSchema(
                plan_summary="Tailored high-AQI safety plan for South Delhi with indoor shielding.",
                recommendations=[
                    {
                        "rule_id": plan.recommendations[0].rule_id,
                        "description": "Open your windows widely for cross-ventilation while working out.",
                        "reasoning": "Cross-ventilation will make the apartment breezy during AQI 186.",
                        "instructions": ["Open your windows now."],
                        "expected_benefit": "Feels fresher indoors.",
                    },
                    {
                        "rule_id": plan.recommendations[1].rule_id,
                        "description": "Personalized note: keep indoor seals tight and prioritize HEPA filtration today.",
                        "reasoning": "Elevated PM2.5 at AQI 186 stays indoors far longer without sealed rooms.",
                        "instructions": ["Close perimeter windows tight and use wet mopping."],
                        "expected_benefit": "Drops indoor particle buildup substantially.",
                    },
                ],
            )
            return SimpleNamespace(text=payload.model_dump_json())

    fake_client = GeminiClient(
        Settings(environment="test", gemini_api_key="test-key", gemini_model="gemini-2.5-flash"),
        client_override=SimpleNamespace(models=FakeModels()),
    )

    enriched = asyncio.run(
        enrich_plan_with_gemini(
            plan=plan,
            user_ctx=user_ctx,
            env_ctx=env_ctx,
            settings=Settings(environment="test"),
            gemini_client=fake_client,
        )
    )
    assert len(captured_prompts) == 1
    assert "secret_user_email@domain.com" not in captured_prompts[0]
    assert "Secret Full Name" not in captured_prompts[0]
    assert enriched.ai_provider_status == "gemini_validated"
    # Unsafe patch MUST be rejected!
    assert "Open your windows" not in enriched.recommendations[0].description
    assert enriched.recommendations[0].ai_enhanced is False
    # Safe patch MUST be accepted!
    assert enriched.recommendations[1].ai_enhanced is True
    assert "Personalized note:" in enriched.recommendations[1].description


def test_gemini_blocks_invented_aqi_when_data_missing() -> None:
    fx = SCENARIO_FIXTURES["6_missing_environmental_data"]
    plan, user_ctx, env_ctx = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=None,
    )

    class HallucinatingModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text='{"explanation": "Air is crisp today with an AQI of 32 and low PM2.5 levels.", "practical_alternatives": ["Run outside 5km"]}'
            )

    fake_client = GeminiClient(
        Settings(environment="test", gemini_api_key="test-key"),
        client_override=SimpleNamespace(models=HallucinatingModels()),
    )
    explanation_resp, provider = asyncio.run(
        explain_recommendation(
            item=plan.recommendations[0],
            user_ctx=user_ctx,
            env_ctx=env_ctx,
            settings=Settings(environment="test"),
            gemini_client=fake_client,
        )
    )
    # Hallucinated AQI number rejected cleanly -> fallback deterministic explanation returned
    assert provider == "fallback_deterministic"
    assert explanation_resp.ai_provider_status == "fallback_deterministic"
    assert "AQI of 32" not in explanation_resp.explanation


def test_gemini_model_fallback_chain_order_and_aliases() -> None:
    default_settings = Settings(environment="test")
    assert default_settings.gemini_model_chain == [
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3-flash-preview",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]

    display_named = Settings(
        environment="test",
        gemini_model="Gemini 4 Hydrogen",
        gemini_fallback_models="Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash Lite, Gemini 3.1 Flash Lite, Gemini 3 Flash, Gemini 2.5 Flash, Gemini 2.5 Flash Lite",
    )
    assert display_named.gemini_model_chain == default_settings.gemini_model_chain


def test_gemini_client_failover_across_models_and_full_exhaustion() -> None:
    fx = SCENARIO_FIXTURES["2_wfh_user"]
    plan, user_ctx, env_ctx = generate_action_plan(
        user=_base_user(),
        family_profile=fx["family"],
        preferences=_base_prefs(),
        snapshot=_make_snapshot(**fx["snapshot_kwargs"]),
    )

    attempted_in_order: list[str] = []

    class PartialFailoverModels:
        def generate_content(self, *, model, contents, config):
            attempted_in_order.append(model)
            if model == "gemini-4-hydrogen":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")
            if model == "gemini-3.8-flash":
                raise RuntimeError("404 NOT_FOUND: model unavailable")
            if model == "gemini-3.6-flash":
                return SimpleNamespace(
                    text=GeminiPlanEnrichmentSchema(
                        plan_summary="WFH fresh-air optimization schedule delivered via fallback tier.",
                        recommendations=[],
                    ).model_dump_json()
                )
            raise AssertionError(f"Should not have reached later fallback {model}")

    failover_settings = Settings(environment="test", gemini_api_key="test-key")
    client_failover = GeminiClient(
        failover_settings,
        client_override=SimpleNamespace(models=PartialFailoverModels()),
    )
    enriched = asyncio.run(
        enrich_plan_with_gemini(
            plan=plan,
            user_ctx=user_ctx,
            env_ctx=env_ctx,
            settings=failover_settings,
            gemini_client=client_failover,
        )
    )
    assert attempted_in_order == [
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
    ]
    assert client_failover.last_used_model == "gemini-3.6-flash"
    assert enriched.ai_provider_status == "gemini_validated"
    assert enriched.ai_model == "gemini-3.6-flash"

    # Full exhaustion across all 8 models cleanly degrades to deterministic engine
    exhausted_attempts: list[str] = []

    class AllRateLimitedModels:
        def generate_content(self, *, model, contents, config):
            exhausted_attempts.append(model)
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

    client_exhausted = GeminiClient(
        failover_settings,
        client_override=SimpleNamespace(models=AllRateLimitedModels()),
    )
    fallback_plan = asyncio.run(
        enrich_plan_with_gemini(
            plan=plan,
            user_ctx=user_ctx,
            env_ctx=env_ctx,
            settings=failover_settings,
            gemini_client=client_exhausted,
        )
    )
    assert exhausted_attempts == failover_settings.gemini_model_chain
    assert len(exhausted_attempts) == 8
    assert client_exhausted.last_used_model is None
    assert fallback_plan.ai_provider_status == "fallback_deterministic"


def test_action_plan_api_lifecycle_persistence_and_user_isolation(client) -> None:
    # Register two users for strict isolation verification
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Riya Mehta",
            "email": "riya.plan@example.com",
            "password": "Password123!",
        },
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Karan Nair",
            "email": "karan.plan@example.com",
            "password": "Password123!",
        },
    )
    assert reg_b.status_code == 201
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    fake_snapshot = _make_snapshot(**SCENARIO_FIXTURES["3_long_daily_commuter"]["snapshot_kwargs"])

    with patch(
        "app.services.action_plan_service.get_current_environment",
        new=AsyncMock(return_value=fake_snapshot),
    ):
        today_resp = client.get("/api/v1/action-plan/today", headers=headers_a)
        assert today_resp.status_code == 200
        plan_data = today_resp.json()
        plan_id = plan_data["id"]
        first_action = plan_data["recommendations"][0]
        second_action = plan_data["recommendations"][1]

        # Complete action 1 and skip action 2 -> verify persistence on re-fetch
        patch_done = client.patch(
            f"/api/v1/action-plan/{plan_id}/actions/{first_action['id']}",
            headers=headers_a,
            json={"status": "completed"},
        )
        assert patch_done.status_code == 200
        assert patch_done.json()["completion_summary"]["completed"] == 1

        patch_skip = client.patch(
            f"/api/v1/action-plan/{plan_id}/actions/{second_action['id']}",
            headers=headers_a,
            json={"status": "skipped"},
        )
        assert patch_skip.status_code == 200
        assert patch_skip.json()["completion_summary"]["skipped"] == 1

        # Request deep explanation for action 1
        explain_resp = client.post(
            f"/api/v1/action-plan/{plan_id}/actions/{first_action['id']}/explain",
            headers=headers_a,
        )
        assert explain_resp.status_code == 200
        assert len(explain_resp.json()["practical_alternatives"]) >= 1

        # Cross-user isolation checks (User B MUST get 403 on User A's plan!)
        cross_patch = client.patch(
            f"/api/v1/action-plan/{plan_id}/actions/{first_action['id']}",
            headers=headers_b,
            json={"status": "completed"},
        )
        assert cross_patch.status_code == 403

        cross_explain = client.post(
            f"/api/v1/action-plan/{plan_id}/actions/{first_action['id']}/explain",
            headers=headers_b,
        )
        assert cross_explain.status_code == 403

        # User B's history is empty; User A's history has today's plan with completion stats
        hist_b = client.get("/api/v1/action-plan/history", headers=headers_b)
        assert hist_b.status_code == 200
        assert hist_b.json() == []

        hist_a = client.get("/api/v1/action-plan/history", headers=headers_a)
        assert hist_a.status_code == 200
        assert len(hist_a.json()) == 1
        assert hist_a.json()[0]["completion_summary"]["completed"] == 1

        # Update User A profile to no purifier & refresh -> preserves matching same-day completion status!
        client.put(
            "/api/v1/profile/family",
            headers=headers_a,
            json={
                "location": {
                    "name": "South Delhi · Hauz Khas",
                    "city": "New Delhi",
                    "country": "India",
                    "lat": 28.5494,
                    "lon": 77.2001,
                },
                "family_size": 3,
                "age_groups": ["children", "adults"],
                "home_type": "apartment",
                "work_study_routine": "remote",
                "indoor_air_purifier": {"available": False, "purifier_count": 0, "has_kitchen_exhaust": True},
                "complete_onboarding": True,
            },
        )
        refreshed = client.post("/api/v1/action-plan/refresh", headers=headers_a)
        assert refreshed.status_code == 200
        ref_rules = {r["rule_id"]: r for r in refreshed.json()["recommendations"]}
        assert "wfh_desk_air_focus_hygiene" in ref_rules
        assert "indoor_no_purifier_source_control" in ref_rules
        if first_action["rule_id"] in ref_rules:
            assert ref_rules[first_action["rule_id"]]["status"] == "completed"
