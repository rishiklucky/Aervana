"""Pydantic schemas for context-aware decision engine, recommendations, and action plans."""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


RecommendationCategory = Literal[
    "pollution_daily_routine",
    "indoor_air",
    "outdoor_activity",
    "transportation",
    "sustainable_lifestyle",
    "family_precautions",
    "weather_planning",
]

PriorityLevel = Literal["high", "medium", "low"]
TimeSlot = Literal["morning", "afternoon", "evening"]
ActivityGroup = Literal["indoor", "outdoor", "travel", "sustainability"]
ActionStatus = Literal["pending", "completed", "skipped"]
DataQualityStatus = Literal["live", "stale", "partial", "missing"]


class SupportingEnvironmentInfo(BaseModel):
    aqi_value: Optional[int] = None
    aqi_category: str = "Unavailable"
    aqi_tier: int = -1
    dominant_pollutant: Optional[str] = None
    pm25_ugm3: Optional[float] = None
    pm10_ugm3: Optional[float] = None
    temperature_c: Optional[float] = None
    humidity_pct: Optional[int] = None
    wind_speed_kmh: Optional[float] = None
    wind_compass: str = "—"
    precipitation_mm: Optional[float] = None
    source: str = "Unavailable"


class DataFreshnessInfo(BaseModel):
    status: DataQualityStatus
    label: str
    fetched_at: Optional[datetime] = None
    freshness_minutes: Optional[int] = None
    is_stale: bool = False


class RecommendationItem(BaseModel):
    id: str
    rule_id: str
    title: str
    category: RecommendationCategory
    priority: PriorityLevel
    priority_score: int = Field(..., ge=0, le=100)
    time_slot: TimeSlot
    activity_group: ActivityGroup
    description: str
    reasoning: str
    instructions: List[str] = Field(default_factory=list, min_length=1)
    expected_benefit: str
    relevant_context: List[str] = Field(default_factory=list)
    supporting_environmental_info: SupportingEnvironmentInfo
    data_freshness: DataFreshnessInfo
    estimated_minutes: int = Field(default=10, ge=1, le=240)
    estimated_co2_saved_kg: float = Field(default=0.0, ge=0.0)
    status: ActionStatus = "pending"
    completed_at: Optional[datetime] = None
    ai_enhanced: bool = False
    ai_model: Optional[str] = None
    ai_explanation: Optional[str] = None
    practical_alternatives: List[str] = Field(default_factory=list)


class CompletionSummary(BaseModel):
    total: int
    completed: int
    skipped: int
    pending: int
    completion_rate_pct: int


class ActionPlanResponse(BaseModel):
    id: str
    user_id: str
    plan_date: str
    location_key: str
    location_name: str
    plan_summary: str
    ai_provider_status: Literal["gemini_validated", "fallback_deterministic"]
    ai_model: Optional[str] = None
    data_freshness: DataFreshnessInfo
    supporting_environmental_info: SupportingEnvironmentInfo
    context_highlights: List[str] = Field(default_factory=list)
    recommendations: List[RecommendationItem]
    completion_summary: CompletionSummary
    generated_at: datetime
    updated_at: datetime


class ActionPlanHistoryItem(BaseModel):
    id: str
    plan_date: str
    location_name: str
    aqi_value: Optional[int] = None
    aqi_category: str
    completion_summary: CompletionSummary
    generated_at: datetime


class ActionStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ActionStatus


class ActionExplanationResponse(BaseModel):
    action_id: str
    rule_id: str
    ai_provider_status: Literal["gemini_validated", "fallback_deterministic"]
    ai_model: Optional[str] = None
    explanation: str
    practical_alternatives: List[str] = Field(default_factory=list)


class GeminiRecommendationPatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rule_id: str
    description: str = Field(..., min_length=10, max_length=450)
    reasoning: str = Field(..., min_length=10, max_length=450)
    instructions: List[str] = Field(..., min_length=1, max_length=5)
    expected_benefit: str = Field(..., min_length=6, max_length=250)


class GeminiPlanEnrichmentSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    plan_summary: str = Field(..., min_length=15, max_length=400)
    recommendations: List[GeminiRecommendationPatch] = Field(default_factory=list)


class DecisionContextDebug(BaseModel):
    location_name: str
    data_quality: DataQualityStatus
    aqi_tier: int
    stagnation_risk: bool
    best_window_label: Optional[str] = None
    has_sensitive_members: bool
    is_wfh: bool
    is_long_commuter: bool
    has_purifier: bool
    previous_completed_rules: List[str] = Field(default_factory=list)
    previous_skipped_rules: List[str] = Field(default_factory=list)
    metadata: Dict[str, str] = Field(default_factory=dict)
