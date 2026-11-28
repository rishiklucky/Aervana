"""Pydantic schemas for user profile, family profile, onboarding, and preferences."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.auth import LocationInfo, UserPublic

AgeGroupOption = Literal[
    "infants_toddlers",
    "children",
    "adults",
    "older_adults",
    "sensitive_respiratory",
]

HomeTypeOption = Literal[
    "apartment",
    "independent_house",
    "villa_townhouse",
    "shared_housing",
    "other",
]

WorkStudyRoutineOption = Literal[
    "office_commute",
    "hybrid",
    "remote",
    "school_university",
    "home_based",
]

TransportPreferenceOption = Literal[
    "petrol_car",
    "diesel_car",
    "carpool",
    "electric_vehicle",
    "metro_transit",
    "bicycle_walk",
]

OutdoorHabitOption = Literal[
    "mostly_indoors",
    "morning_walk",
    "evening_walk",
    "outdoor_fitness",
    "children_outdoor_play",
]

SustainabilityPreferenceOption = Literal[
    "low_emission_commute",
    "indoor_air_hygiene",
    "energy_conservation",
    "community_challenges",
]


class DailyCommuteInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    distance_km: float = Field(default=12.0, ge=0, le=200)
    days_per_week: int = Field(default=5, ge=0, le=7)
    time_window: Literal["morning_peak", "midday", "evening", "flexible"] = "morning_peak"


class IndoorPurifierInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    available: bool = False
    purifier_count: int = Field(default=0, ge=0, le=15)
    has_kitchen_exhaust: bool = True


class FamilyProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: LocationInfo = Field(default_factory=LocationInfo)
    family_size: int = Field(default=1, ge=1, le=20)
    age_groups: List[AgeGroupOption] = Field(default_factory=list, max_length=5)
    home_type: HomeTypeOption = "apartment"
    work_study_routine: WorkStudyRoutineOption = "hybrid"
    daily_commute: DailyCommuteInfo = Field(default_factory=DailyCommuteInfo)
    transportation_preference: TransportPreferenceOption = "metro_transit"
    outdoor_activity_habits: List[OutdoorHabitOption] = Field(
        default_factory=lambda: ["morning_walk"], max_length=5
    )
    indoor_air_purifier: IndoorPurifierInfo = Field(default_factory=IndoorPurifierInfo)
    sustainability_preferences: List[SustainabilityPreferenceOption] = Field(
        default_factory=lambda: ["low_emission_commute", "indoor_air_hygiene"], max_length=4
    )
    complete_onboarding: bool = True

    @field_validator("age_groups", "outdoor_activity_habits", "sustainability_preferences")
    @classmethod
    def deduplicate_list(cls, values: list) -> list:
        seen = []
        for item in values:
            if item not in seen:
                seen.append(item)
        return seen


class FamilyProfileResponse(BaseModel):
    id: str
    user_id: str
    location: LocationInfo
    family_size: int
    age_groups: List[AgeGroupOption]
    home_type: HomeTypeOption
    work_study_routine: WorkStudyRoutineOption
    daily_commute: DailyCommuteInfo
    transportation_preference: TransportPreferenceOption
    outdoor_activity_habits: List[OutdoorHabitOption]
    indoor_air_purifier: IndoorPurifierInfo
    sustainability_preferences: List[SustainabilityPreferenceOption]
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    active_location: Optional[LocationInfo] = None

    @field_validator("full_name")
    @classmethod
    def clean_optional_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned


class PreferencesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature_unit: Literal["celsius", "fahrenheit"] = "celsius"
    aqi_standard: Literal["US_EPA"] = "US_EPA"
    aqi_alert_threshold: int = Field(default=101, ge=50, le=300)
    notifications_enabled: bool = True
    daily_summary_opt_in: bool = False
    privacy_minimal_mode: bool = True


class PreferencesResponse(BaseModel):
    id: str
    user_id: str
    temperature_unit: Literal["celsius", "fahrenheit"]
    aqi_standard: Literal["US_EPA"]
    aqi_alert_threshold: int
    notifications_enabled: bool
    daily_summary_opt_in: bool
    privacy_minimal_mode: bool
    updated_at: datetime


class CurrentSessionBundleResponse(BaseModel):
    user: UserPublic
    family_profile: FamilyProfileResponse
    preferences: PreferencesResponse
