"""Phase 6 tests for deterministic simulator math, factors, edge cases, AI & API isolation."""

import asyncio
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.models.simulator import SimulationInputRequest, _GeminiSimExplainSchema
from app.services.engine.emissions import (
    calculate_lifestyle_impact,
    compute_commute_savings,
)
from app.services.external.gemini_client import GeminiClient
from app.services.simulator_service import explain_simulation_result, run_simulation
from tests.conftest import InMemoryDatabase


def test_known_value_petrol_to_metro_electricity_and_diet_calculations() -> None:
    res = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="metro_transit",
        trip_distance_km=10.0,
        trips_per_week=10,
        baseline_passengers=1,
        alternative_passengers=1,
        vehicle_size="standard",
        grid_profile="mixed_average",
        electricity_kwh_saved_weekly=20.0,
        plant_forward_meals_weekly=2,
    )
    # Commute: (0.192 - 0.035) * 100 km = 15.70 kg/wk; reduction = 15.7 / 19.2 = 81.77% -> 82%
    assert res["commute_per_trip_base_kg"] == pytest.approx(1.92, abs=0.01)
    assert res["commute_per_trip_alt_kg"] == pytest.approx(0.35, abs=0.01)
    assert res["commute_weekly_saved_kg"] == pytest.approx(15.7, abs=0.01)
    assert res["reduction_pct"] == 82
    # Electricity: 20 * 0.433 = 8.66 kg/wk; meals: 2 * 2.5 = 5.0 kg/wk
    assert res["electricity_weekly_saved_kg"] == pytest.approx(8.66, abs=0.01)
    assert res["lifestyle_weekly_saved_kg"] == pytest.approx(5.0, abs=0.01)
    assert res["total_weekly_saved_kg"] == pytest.approx(29.36, abs=0.01)
    assert res["total_monthly_saved_kg"] == pytest.approx(29.36 * 4.33, abs=0.2)
    assert res["total_yearly_saved_kg"] == pytest.approx(29.36 * 52.0, abs=0.5)
    assert len(res["mode_comparisons"]) == 7


def test_carpool_passengers_ev_grid_and_vehicle_size_assumptions() -> None:
    carpool_4 = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="carpool",
        trip_distance_km=10.0,
        trips_per_week=10,
        alternative_passengers=4,
    )
    # 0.192 / 4 = 0.048 kg CO2e/p-km -> weekly alt = 4.8 kg -> saved = 14.4 kg
    assert carpool_4["alternative_factor"] == pytest.approx(0.048, abs=0.001)
    assert carpool_4["commute_weekly_saved_kg"] == pytest.approx(14.4, abs=0.05)

    ev_renewables = calculate_lifestyle_impact(
        baseline_mode="diesel_car",
        alternative_mode="electric_vehicle",
        trip_distance_km=20.0,
        trips_per_week=10,
        grid_profile="renewables_heavy",
    )
    ev_coal = calculate_lifestyle_impact(
        baseline_mode="diesel_car",
        alternative_mode="electric_vehicle",
        trip_distance_km=20.0,
        trips_per_week=10,
        grid_profile="coal_heavy",
    )
    assert ev_renewables["alternative_factor"] == pytest.approx(0.015, abs=0.001)
    assert ev_coal["alternative_factor"] == pytest.approx(0.1065, abs=0.001)
    assert ev_renewables["commute_weekly_saved_kg"] > ev_coal["commute_weekly_saved_kg"]

    # Backwards-compatible compute_commute_savings helper remains accurate
    compat = compute_commute_savings("petrol_car", "cycling", 15.0, 4)
    assert compat["weekly_saved_kg"] == pytest.approx(0.192 * 15.0 * 4, abs=0.1)


def test_simulator_edge_cases_and_reproducibility() -> None:
    zero_active = calculate_lifestyle_impact(
        baseline_mode="cycling",
        alternative_mode="walking",
        trip_distance_km=5.0,
        trips_per_week=10,
    )
    assert zero_active["commute_weekly_saved_kg"] == 0.0
    assert zero_active["reduction_pct"] == 0

    # Dirtier alternative does not produce negative saved emissions
    worse_alt = calculate_lifestyle_impact(
        baseline_mode="metro_transit",
        alternative_mode="petrol_car",
        trip_distance_km=10.0,
        trips_per_week=10,
    )
    assert worse_alt["commute_weekly_saved_kg"] == 0.0

    # Deterministic reproducibility
    run_1 = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="walking",
        trip_distance_km=4.5,
        trips_per_week=12,
        electricity_kwh_saved_weekly=14.0,
    )
    run_2 = calculate_lifestyle_impact(
        baseline_mode="petrol_car",
        alternative_mode="walking",
        trip_distance_km=4.5,
        trips_per_week=12,
        electricity_kwh_saved_weekly=14.0,
    )
    assert run_1 == run_2


def test_simulator_rejects_invalid_inputs_via_api(client) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Sim Validator", "email": "simval@example.com", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Zero distance rejected (422)
    assert (
        client.post(
            "/api/v1/simulator/calculate",
            headers=headers,
            json={"trip_distance_km": 0, "trips_per_week": 10},
        ).status_code
        == 422
    )
    # Zero trips rejected (422)
    assert (
        client.post(
            "/api/v1/simulator/calculate",
            headers=headers,
            json={"trip_distance_km": 10, "trips_per_week": 0},
        ).status_code
        == 422
    )
    # Carpool with 1 passenger rejected (422)
    carpool_bad = client.post(
        "/api/v1/simulator/calculate",
        headers=headers,
        json={
            "baseline_mode": "petrol_car",
            "alternative_mode": "carpool",
            "alternative_passengers": 1,
        },
    )
    assert carpool_bad.status_code == 422


def test_simulator_ai_explain_respects_boundaries_and_rejects_hallucinated_aqi_claims() -> None:
    db = InMemoryDatabase()
    saved = run_simulation(
        db=db,
        user_id="user_sim_1",
        payload=SimulationInputRequest(
            baseline_mode="petrol_car",
            alternative_mode="metro_transit",
            trip_distance_km=10.0,
            trips_per_week=10,
            electricity_kwh_saved_weekly=0.0,
            plant_forward_meals_weekly=0,
        ),
    )

    # AI claiming individual commute drops ambient city AQI -> MUST BE REJECTED
    class BadBoundaryModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text=_GeminiSimExplainSchema(
                    explanation="Your metro switch lowers city AQI by 20 points immediately across the neighborhood.",
                    practical_takeaways=["Keep riding transit daily."],
                ).model_dump_json()
            )

    settings = Settings(environment="test", gemini_api_key="test-key")
    bad_client = GeminiClient(settings, client_override=SimpleNamespace(models=BadBoundaryModels()))
    fallback_resp = asyncio.run(
        explain_simulation_result(
            db=db,
            settings=settings,
            user_id="user_sim_1",
            simulation_id=saved.id,
            gemini_client=bad_client,
        )
    )
    assert fallback_resp.ai_provider_status == "fallback_deterministic"
    assert "15.7 kg co2e/week" in fallback_resp.explanation.lower()

    # Valid explanation honoring boundaries & numbers -> accepted
    class GoodExplainModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text=_GeminiSimExplainSchema(
                    explanation="Shifting 10 weekly 10 km petrol trips to public transit avoids 15.7 kg CO2e/week and cuts tailpipe corridor emissions without altering neighborhood AQI alone.",
                    practical_takeaways=["Personal weekly reduction: 15.7 kg CO2e/week."],
                ).model_dump_json()
            )

    good_client = GeminiClient(settings, client_override=SimpleNamespace(models=GoodExplainModels()))
    ok_resp = asyncio.run(
        explain_simulation_result(
            db=db,
            settings=settings,
            user_id="user_sim_1",
            simulation_id=saved.id,
            gemini_client=good_client,
        )
    )
    assert ok_resp.ai_provider_status == "gemini_validated"
    assert ok_resp.ai_model == "gemini-4-hydrogen"


def test_simulator_api_methodology_persistence_history_and_user_isolation(client) -> None:
    meth = client.get("/api/v1/simulator/methodology")
    assert meth.status_code == 200
    assert meth.json()["transport_factors"]["petrol_car"]["factor_kg_per_km"] == 0.192
    assert len(meth.json()["scientific_boundaries"]) == 4

    reg_a = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Sim A", "email": "sima@example.com", "password": "Password123!"},
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
    reg_b = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Sim B", "email": "simb@example.com", "password": "Password123!"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # Non-saved draft calculation does not appear in history
    draft = client.post(
        "/api/v1/simulator/calculate",
        headers=headers_a,
        json={"trip_distance_km": 8.0, "trips_per_week": 6, "save_to_history": False},
    )
    assert draft.status_code == 200
    assert draft.json()["saved"] is False
    assert client.get("/api/v1/simulator/history", headers=headers_a).json() == []

    # Saved scenario persists and enforces user isolation
    saved = client.post(
        "/api/v1/simulator/calculate",
        headers=headers_a,
        json={
            "scenario_label": "Commute + AC Savings",
            "baseline_mode": "petrol_car",
            "alternative_mode": "cycling",
            "trip_distance_km": 5.0,
            "trips_per_week": 10,
            "electricity_kwh_saved_weekly": 10.0,
            "plant_forward_meals_weekly": 1,
            "save_to_history": True,
        },
    )
    assert saved.status_code == 200
    sim_id = saved.json()["id"]
    assert saved.json()["scientific_boundaries"]["ambient_aqi"]

    assert len(client.get("/api/v1/simulator/history", headers=headers_a).json()) == 1
    assert client.get("/api/v1/simulator/history", headers=headers_b).json() == []

    # Explain endpoint succeeds for owner, 403 for User B
    assert client.post(f"/api/v1/simulator/{sim_id}/explain", headers=headers_a).status_code == 200
    assert client.post(f"/api/v1/simulator/{sim_id}/explain", headers=headers_b).status_code == 403
    assert client.delete(f"/api/v1/simulator/{sim_id}", headers=headers_b).status_code == 403

    assert client.delete(f"/api/v1/simulator/{sim_id}", headers=headers_a).status_code == 204
    assert client.get("/api/v1/simulator/history", headers=headers_a).json() == []
