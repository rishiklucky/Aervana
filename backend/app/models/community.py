"""Pydantic schemas for community challenges, personal goals, activity logs & analytics."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

GoalCategory = Literal[
    "active_travel",
    "low_carbon_commute",
    "energy_saving",
    "zero_waste",
    "daily_habits",
]


class ChallengeItemResponse(BaseModel):
    id: str
    slug: str
    title: str
    description: str
    category: str
    category_label: str
    unit: str
    target_count: int
    co2_per_unit_kg: float
    participant_count: int
    joined: bool = False
    progress_count: int = 0
    progress_pct: int = 0
    completed: bool = False
    joined_at: Optional[datetime] = None


class ChallengeProgressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    increment: int = Field(default=1, ge=1, le=20)
    note: Optional[str] = Field(default=None, max_length=160)


class SustainabilityLogCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_type: GoalCategory
    title: str = Field(..., min_length=2, max_length=100)
    units: int = Field(default=1, ge=1, le=30)
    note: Optional[str] = Field(default=None, max_length=180)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Activity title must contain at least 2 characters.")
        return cleaned


class SustainabilityLogItem(BaseModel):
    id: str
    activity_type: str
    title: str
    units: int
    co2_saved_kg: float
    note: Optional[str] = None
    date: str
    created_at: datetime


class UserGoalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=100)
    category: GoalCategory = "daily_habits"
    target_value: int = Field(..., ge=1, le=200)
    unit: str = Field(default="actions", min_length=1, max_length=30)

    @field_validator("title", "unit")
    @classmethod
    def clean_fields(cls, value: str) -> str:
        return " ".join(value.split())


class UserGoalProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_value: Optional[int] = Field(default=None, ge=0, le=500)
    increment: Optional[int] = Field(default=None, ge=1, le=50)


class UserGoalItem(BaseModel):
    id: str
    user_id: str
    title: str
    category: GoalCategory
    target_value: int
    current_value: int
    unit: str
    progress_pct: int
    completed: bool
    created_at: datetime
    updated_at: datetime


class AchievementBadgeItem(BaseModel):
    id: str
    title: str
    description: str
    criteria: str
    unlocked: bool
    progress_label: str


class AnalyticsTimeBucket(BaseModel):
    label: str
    completed_actions: int
    activity_checkins: int
    co2_saved_kg: float


class RecommendationHistorySummaryItem(BaseModel):
    id: str
    plan_date: str
    location_name: str
    aqi_value: Optional[int] = None
    aqi_category: str
    completed: int
    total: int
    completion_rate_pct: int


class AnalyticsSummaryTotals(BaseModel):
    completed_actions_total: int
    total_plan_actions: int
    action_completion_rate_pct: int
    challenges_joined: int
    challenges_completed: int
    community_participants_total: int
    goals_total: int
    goals_completed: int
    simulator_scenarios_count: int
    co2_from_actions_kg: float
    co2_from_logs_kg: float
    total_verified_co2_saved_kg: float


class CommunityAnalyticsOverviewResponse(BaseModel):
    summary: AnalyticsSummaryTotals
    challenges: List[ChallengeItemResponse]
    goals: List[UserGoalItem]
    achievements: List[AchievementBadgeItem]
    weekly_progress: List[AnalyticsTimeBucket]
    monthly_progress: List[AnalyticsTimeBucket]
    activity_history: List[SustainabilityLogItem]
    recommendation_history: List[RecommendationHistorySummaryItem]
    honesty_note: str
