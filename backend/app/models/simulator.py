"""Pydantic schemas for the Environmental Impact Simulator & persistence."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TransportMode = Literal[
    "petrol_car",
    "diesel_car",
    "carpool",
    "electric_vehicle",
    "metro_transit",
    "cycling",
    "walking",
]
VehicleSizeClass = Literal["compact", "standard", "large_suv"]
GridProfile = Literal["renewables_heavy", "mixed_average", "coal_heavy"]
AiProviderStatus = Literal["gemini_validated", "fallback_deterministic"]


class SimulationInputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_label: Optional[str] = Field(default=None, min_length=2, max_length=80)
    baseline_mode: TransportMode = "petrol_car"
    alternative_mode: TransportMode = "metro_transit"
    trip_distance_km: float = Field(default=9.0, ge=0.5, le=250.0)
    trips_per_week: int = Field(default=10, ge=1, le=40)
    baseline_passengers: int = Field(default=1, ge=1, le=6)
    alternative_passengers: Optional[int] = Field(default=None, ge=1, le=6)
    vehicle_size: VehicleSizeClass = "standard"
    grid_profile: GridProfile = "mixed_average"
    electricity_kwh_saved_weekly: float = Field(default=10.0, ge=0.0, le=300.0)
    plant_forward_meals_weekly: int = Field(default=2, ge=0, le=21)
    save_to_history: bool = True

    @model_validator(mode="after")
    def validate_carpool_passengers(self) -> "SimulationInputRequest":
        if self.alternative_mode == "carpool":
            pax = 2 if self.alternative_passengers is None else self.alternative_passengers
            if pax < 2:
                raise ValueError("Carpooling requires at least 2 passengers.")
            self.alternative_passengers = pax
        elif self.alternative_passengers is None:
            self.alternative_passengers = 1
        return self


class ModeComparisonBar(BaseModel):
    mode: str
    label: str
    effective_factor_kg_per_km: float
    weekly_co2_kg: float
    yearly_co2_kg: float


class MethodologyAssumption(BaseModel):
    name: str
    value: str
    unit: str
    source: str
    notes: str


class ScientificBoundaries(BaseModel):
    carbon_emissions: str
    local_pollutants: str
    personal_exposure: str
    ambient_aqi: str


class SimulationResultResponse(BaseModel):
    id: str
    user_id: str
    scenario_label: str
    inputs: SimulationInputRequest
    baseline_factor: float
    alternative_factor: float
    weekly_distance_km: float
    commute_per_trip_base_kg: float
    commute_per_trip_alt_kg: float
    baseline_weekly_total_kg: float
    alternative_weekly_total_kg: float
    commute_weekly_saved_kg: float
    electricity_weekly_saved_kg: float
    lifestyle_weekly_saved_kg: float
    total_weekly_saved_kg: float
    total_monthly_saved_kg: float
    total_yearly_saved_kg: float
    reduction_pct: int
    mode_comparisons: List[ModeComparisonBar]
    assumptions: List[MethodologyAssumption]
    scientific_boundaries: ScientificBoundaries
    ai_explanation: Optional[str] = None
    ai_provider_status: Optional[AiProviderStatus] = None
    ai_model: Optional[str] = None
    saved: bool = True
    created_at: datetime


class SimulationHistoryItem(BaseModel):
    id: str
    scenario_label: str
    baseline_mode: str
    alternative_mode: str
    trip_distance_km: float
    trips_per_week: int
    total_weekly_saved_kg: float
    total_yearly_saved_kg: float
    reduction_pct: int
    created_at: datetime


class SimulationExplainResponse(BaseModel):
    simulation_id: str
    ai_provider_status: AiProviderStatus
    ai_model: Optional[str] = None
    explanation: str
    practical_takeaways: List[str] = Field(default_factory=list)


class SimulatorMethodologyResponse(BaseModel):
    transport_factors: dict
    vehicle_size_multipliers: dict
    grid_intensity_factors: dict
    plant_meal_swap_kg_co2e: float
    ev_kwh_per_km: float
    formulas: List[str]
    scientific_boundaries: List[str]


class _GeminiSimExplainSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    explanation: str = Field(..., min_length=20, max_length=1200)
    practical_takeaways: List[str] = Field(..., min_length=1, max_length=4)
