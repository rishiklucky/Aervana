"""Simulator calculation orchestration, MongoDB persistence & grounded Gemini explainability."""

import json
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import status
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import Settings
from app.core.exceptions import AervanaException
from app.models.simulator import (
    MethodologyAssumption,
    ModeComparisonBar,
    ScientificBoundaries,
    SimulationExplainResponse,
    SimulationHistoryItem,
    SimulationInputRequest,
    SimulationResultResponse,
    SimulatorMethodologyResponse,
    _GeminiSimExplainSchema,
)
from app.services.engine.emissions import (
    EV_KWH_PER_KM,
    GRID_INTENSITY_FACTORS,
    PLANT_MEAL_SWAP_KG_CO2E,
    TRANSPORT_EMISSION_FACTORS,
    TRANSPORT_LABELS,
    VEHICLE_SIZE_MULTIPLIERS,
    calculate_lifestyle_impact,
)
from app.services.external.gemini_client import GeminiClient

SIM_SYSTEM_INSTRUCTION = (
    "You explain pre-calculated CO2e savings and sustainable lifestyle comparisons concisely and encouragingly. "
    "STRICT RULES: "
    "(1) Never recalculate, invent, or alter any kg CO2e values, distances, or percentages—use only the exact provided Python figures. "
    "(2) Clearly respect scientific boundaries: state that personal trip reductions cut carbon footprint and local corridor exhaust, "
    "NEVER claim a single user's commute directly lowers neighborhood ambient AQI readings."
)


def get_methodology_metadata() -> SimulatorMethodologyResponse:
    """Return authoritative documented factors, assumptions, and calculation formulas."""
    return SimulatorMethodologyResponse(
        transport_factors={
            k: {"factor_kg_per_km": v, "label": TRANSPORT_LABELS[k]}
            for k, v in TRANSPORT_EMISSION_FACTORS.items()
            if k != "bicycle_walk"
        },
        vehicle_size_multipliers=VEHICLE_SIZE_MULTIPLIERS,
        grid_intensity_factors={
            k: {"kg_co2e_per_kwh": v[0], "label": v[1]}
            for k, v in GRID_INTENSITY_FACTORS.items()
        },
        plant_meal_swap_kg_co2e=PLANT_MEAL_SWAP_KG_CO2E,
        ev_kwh_per_km=EV_KWH_PER_KM,
        formulas=[
            "Weekly Commute Avoided (kg CO2e) = max(0, EF_base - EF_alt) * TripDistanceKm * TripsPerWeek",
            "Weekly Electricity Avoided (kg CO2e) = kWhSavedPerWeek * GridIntensity(kg CO2e/kWh)",
            "Weekly Lifestyle Meal Swap Avoided (kg CO2e) = SwappedMealsPerWeek * 2.5",
            "Monthly Avoided = Weekly Avoided * 4.33; Yearly Avoided = Weekly Avoided * 52",
        ],
        scientific_boundaries=[
            "Carbon emissions (kg CO2e avoided): global greenhouse gas impact of transport, electricity, and diet choices.",
            "Local pollutant emissions (NOx / tailpipe PM2.5): eliminated when shifting away from combustion exhaust.",
            "Personal exposure (µg/m³ inhaled): depends on travel corridor, traffic idling, and indoor/cabin filtration.",
            "Ambient neighborhood AQI: aggregate city-scale index not directly changed by a single trip alone.",
        ],
    )


def _serialize_simulation_doc(doc: dict) -> SimulationResultResponse:
    return SimulationResultResponse(
        id=str(doc.get("id") or doc["_id"]),
        user_id=str(doc["user_id"]),
        scenario_label=str(doc["scenario_label"]),
        inputs=SimulationInputRequest(**doc["inputs"]),
        baseline_factor=doc["baseline_factor"],
        alternative_factor=doc["alternative_factor"],
        weekly_distance_km=doc["weekly_distance_km"],
        commute_per_trip_base_kg=doc["commute_per_trip_base_kg"],
        commute_per_trip_alt_kg=doc["commute_per_trip_alt_kg"],
        baseline_weekly_total_kg=doc["baseline_weekly_total_kg"],
        alternative_weekly_total_kg=doc["alternative_weekly_total_kg"],
        commute_weekly_saved_kg=doc["commute_weekly_saved_kg"],
        electricity_weekly_saved_kg=doc["electricity_weekly_saved_kg"],
        lifestyle_weekly_saved_kg=doc["lifestyle_weekly_saved_kg"],
        total_weekly_saved_kg=doc["total_weekly_saved_kg"],
        total_monthly_saved_kg=doc["total_monthly_saved_kg"],
        total_yearly_saved_kg=doc["total_yearly_saved_kg"],
        reduction_pct=doc["reduction_pct"],
        mode_comparisons=[ModeComparisonBar(**b) for b in doc["mode_comparisons"]],
        assumptions=[MethodologyAssumption(**a) for a in doc["assumptions"]],
        scientific_boundaries=ScientificBoundaries(**doc["scientific_boundaries"]),
        ai_explanation=doc.get("ai_explanation"),
        ai_provider_status=doc.get("ai_provider_status"),
        ai_model=doc.get("ai_model"),
        saved=bool(doc.get("saved", True)),
        created_at=doc["created_at"],
    )


def run_simulation(
    *,
    db: Optional[Database],
    user_id: str,
    payload: SimulationInputRequest,
) -> SimulationResultResponse:
    """Compute deterministic scenario savings and optionally persist to impact_simulations."""
    now = datetime.now(timezone.utc)
    calc = calculate_lifestyle_impact(
        baseline_mode=payload.baseline_mode,
        alternative_mode=payload.alternative_mode,
        trip_distance_km=payload.trip_distance_km,
        trips_per_week=payload.trips_per_week,
        baseline_passengers=payload.baseline_passengers,
        alternative_passengers=payload.alternative_passengers,
        vehicle_size=payload.vehicle_size,
        grid_profile=payload.grid_profile,
        electricity_kwh_saved_weekly=payload.electricity_kwh_saved_weekly,
        plant_forward_meals_weekly=payload.plant_forward_meals_weekly,
    )

    default_label = (
        f"{TRANSPORT_LABELS.get(payload.baseline_mode, payload.baseline_mode)} → "
        f"{TRANSPORT_LABELS.get(payload.alternative_mode, payload.alternative_mode)} "
        f"({payload.trip_distance_km:.1f} km × {payload.trips_per_week}/wk)"
    )
    label = payload.scenario_label or default_label
    sim_id = f"sim_{uuid.uuid4().hex[:12]}"

    doc = {
        "id": sim_id,
        "user_id": user_id,
        "scenario_label": label,
        "inputs": payload.model_dump(mode="python"),
        "saved": bool(payload.save_to_history and db is not None),
        "created_at": now,
        "ai_explanation": None,
        "ai_provider_status": None,
        "ai_model": None,
        **calc,
    }
    if payload.save_to_history and db is not None:
        db["impact_simulations"].insert_one(doc)

    return _serialize_simulation_doc(doc)


def _get_owned_simulation(db: Database, user_id: str, simulation_id: str) -> dict:
    doc = db["impact_simulations"].find_one({"id": simulation_id})
    if doc is None:
        raise AervanaException(
            code="SIMULATION_NOT_FOUND",
            message="Saved simulation scenario could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if str(doc.get("user_id")) != user_id:
        raise AervanaException(
            code="FORBIDDEN_RESOURCE_ACCESS",
            message="You do not have permission to access another user's simulation.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return doc


def list_simulation_history(
    *,
    db: Database,
    user_id: str,
    limit: int = 20,
) -> List[SimulationHistoryItem]:
    cursor = (
        db["impact_simulations"]
        .find(
            {"user_id": user_id},
            {
                "id": 1,
                "scenario_label": 1,
                "inputs": 1,
                "total_weekly_saved_kg": 1,
                "total_yearly_saved_kg": 1,
                "reduction_pct": 1,
                "created_at": 1,
            },
        )
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    items: List[SimulationHistoryItem] = []
    for doc in cursor:
        inputs = doc.get("inputs") or {}
        items.append(
            SimulationHistoryItem(
                id=str(doc.get("id") or doc["_id"]),
                scenario_label=str(doc["scenario_label"]),
                baseline_mode=str(inputs.get("baseline_mode", "petrol_car")),
                alternative_mode=str(inputs.get("alternative_mode", "metro_transit")),
                trip_distance_km=float(inputs.get("trip_distance_km", 0.0)),
                trips_per_week=int(inputs.get("trips_per_week", 1)),
                total_weekly_saved_kg=float(doc["total_weekly_saved_kg"]),
                total_yearly_saved_kg=float(doc["total_yearly_saved_kg"]),
                reduction_pct=int(doc["reduction_pct"]),
                created_at=doc["created_at"],
            )
        )
    return items


def delete_simulation(*, db: Database, user_id: str, simulation_id: str) -> None:
    _get_owned_simulation(db, user_id, simulation_id)
    db["impact_simulations"].delete_one({"id": simulation_id, "user_id": user_id})


def _passes_simulation_guardrails(parsed: _GeminiSimExplainSchema, doc: dict) -> bool:
    """Reject responses claiming individual commutes lower city AQI or misstating computed CO2."""
    lowered = f"{parsed.explanation} {' '.join(parsed.practical_takeaways)}".lower()
    bad_aqi_claims = (
        r"\blowers?\s+(?:city|neighborhood|ambient)\s+aqi\b",
        r"\breduces?\s+ambient\s+aqi\s+by\b",
        r"\bdrops?\s+aqi\s+by\b",
    )
    if any(re.search(pattern, lowered) for pattern in bad_aqi_claims):
        return False

    # Verify if Gemini quotes a weekly or yearly CO2 number, it does not blatantly contradict Python output
    weekly = float(doc["total_weekly_saved_kg"])
    yearly = float(doc["total_yearly_saved_kg"])
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*kg\s*co2(?:e)?\s*/?\s*(week|year)", lowered):
        quoted = float(m.group(1))
        period = m.group(2)
        truth = weekly if period == "week" else yearly
        if truth > 0 and abs(quoted - truth) / truth > 0.25:
            return False
    return True


async def explain_simulation_result(
    *,
    db: Database,
    settings: Settings,
    user_id: str,
    simulation_id: str,
    gemini_client: Optional[GeminiClient] = None,
) -> SimulationExplainResponse:
    """Generate a grounded narrative explanation of calculated CO2e savings (never inventing math)."""
    doc = _get_owned_simulation(db, user_id, simulation_id)
    inputs = doc["inputs"]

    fallback_explanation = (
        f"By choosing {doc['scenario_label']} alongside {inputs['electricity_kwh_saved_weekly']} kWh/week of "
        f"home electricity conservation and {inputs['plant_forward_meals_weekly']} plant-forward meal swap(s)/week, "
        f"your estimated footprint drops by {doc['total_weekly_saved_kg']} kg CO2e/week "
        f"({doc['total_monthly_saved_kg']} kg/month · {doc['total_yearly_saved_kg']} kg/year). "
        "Commute switching eliminates tailpipe NOx and exhaust particles along your route, while leaving neighborhood ambient AQI dependent on broader regional sources."
    )
    fallback_takeaways = [
        f"Commute savings contribute {doc['commute_weekly_saved_kg']} kg CO2e/week ({doc['reduction_pct']}% commute cut).",
        f"Household electricity conservation adds {doc['electricity_weekly_saved_kg']} kg CO2e/week under your selected grid mix.",
        "Zero-tailpipe active or transit legs keep personal exposure lower along calmer parallel streets.",
    ]

    client = gemini_client or GeminiClient(settings)
    if client.is_configured:
        grounded = {
            "scenario_label": doc["scenario_label"],
            "commute_per_trip_base_kg": doc["commute_per_trip_base_kg"],
            "commute_per_trip_alt_kg": doc["commute_per_trip_alt_kg"],
            "commute_weekly_saved_kg": doc["commute_weekly_saved_kg"],
            "electricity_weekly_saved_kg": doc["electricity_weekly_saved_kg"],
            "lifestyle_weekly_saved_kg": doc["lifestyle_weekly_saved_kg"],
            "total_weekly_saved_kg": doc["total_weekly_saved_kg"],
            "total_monthly_saved_kg": doc["total_monthly_saved_kg"],
            "total_yearly_saved_kg": doc["total_yearly_saved_kg"],
            "reduction_pct": doc["reduction_pct"],
            "scientific_boundaries": doc["scientific_boundaries"],
        }
        parsed = await client.generate_structured_json(
            system_instruction=SIM_SYSTEM_INSTRUCTION,
            user_prompt=(
                "Explain these deterministic impact numbers clearly in everyday terms without inventing any numbers:\n\n"
                + json.dumps(grounded, ensure_ascii=False)
            ),
            response_schema=_GeminiSimExplainSchema,
            max_output_tokens=900,
        )
        if isinstance(parsed, _GeminiSimExplainSchema) and _passes_simulation_guardrails(parsed, doc):
            db["impact_simulations"].update_one(
                {"id": simulation_id, "user_id": user_id},
                {
                    "$set": {
                        "ai_explanation": parsed.explanation,
                        "ai_provider_status": "gemini_validated",
                        "ai_model": client.last_used_model,
                    }
                },
            )
            return SimulationExplainResponse(
                simulation_id=simulation_id,
                ai_provider_status="gemini_validated",
                ai_model=client.last_used_model,
                explanation=parsed.explanation,
                practical_takeaways=parsed.practical_takeaways,
            )

    db["impact_simulations"].update_one(
        {"id": simulation_id, "user_id": user_id},
        {
            "$set": {
                "ai_explanation": fallback_explanation,
                "ai_provider_status": "fallback_deterministic",
                "ai_model": None,
            }
        },
    )
    return SimulationExplainResponse(
        simulation_id=simulation_id,
        ai_provider_status="fallback_deterministic",
        ai_model=None,
        explanation=fallback_explanation,
        practical_takeaways=fallback_takeaways,
    )
