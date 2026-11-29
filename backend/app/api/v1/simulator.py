"""Protected routes for deterministic lifestyle impact simulation & scenario history."""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_ai_rate_limit, enforce_write_rate_limit
from app.core.security import get_current_user
from app.models.simulator import (
    SimulationExplainResponse,
    SimulationHistoryItem,
    SimulationInputRequest,
    SimulationResultResponse,
    SimulatorMethodologyResponse,
)
from app.services.simulator_service import (
    delete_simulation,
    explain_simulation_result,
    get_methodology_metadata,
    list_simulation_history,
    run_simulation,
)

router = APIRouter(prefix="/simulator", tags=["Impact Simulator"])


@router.get(
    "/methodology",
    response_model=SimulatorMethodologyResponse,
    summary="Get documented DEFRA/US EPA emission factors, assumptions, and formulas",
)
async def read_simulator_methodology() -> SimulatorMethodologyResponse:
    """Return emission factor constants, assumptions, and calculation formulas."""
    return get_methodology_metadata()


@router.post(
    "/calculate",
    response_model=SimulationResultResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Calculate deterministic transport, electricity & lifestyle CO2e savings",
)
async def calculate_simulation(
    payload: SimulationInputRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> SimulationResultResponse:
    """Compute transport, home electricity, and dietary swap CO2e reductions."""
    return run_simulation(
        db=db,
        user_id=str(current_user["id"]),
        payload=payload,
    )


@router.get(
    "/history",
    response_model=List[SimulationHistoryItem],
    summary="List saved historical impact comparisons for the authenticated user",
)
async def read_simulation_history(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[SimulationHistoryItem]:
    """List saved impact simulation comparisons for the authenticated user."""
    return list_simulation_history(
        db=db,
        user_id=str(current_user["id"]),
        limit=limit,
    )


@router.delete(
    "/{simulation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(enforce_write_rate_limit)],
    summary="Delete a saved simulation scenario",
)
async def remove_simulation(
    simulation_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> None:
    """Delete an owned saved simulation scenario."""
    delete_simulation(
        db=db,
        user_id=str(current_user["id"]),
        simulation_id=simulation_id,
    )


@router.post(
    "/{simulation_id}/explain",
    response_model=SimulationExplainResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate grounded Gemini/deterministic narrative explaining saved simulation results",
)
async def explain_saved_simulation(
    simulation_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SimulationExplainResponse:
    """Explain saved impact calculation results with strict numeric and scientific bounds."""
    return await explain_simulation_result(
        db=db,
        settings=settings,
        user_id=str(current_user["id"]),
        simulation_id=simulation_id,
    )
