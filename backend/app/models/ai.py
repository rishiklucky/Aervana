"""Pydantic schemas for the context-aware conversational AI assistant."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

ChatMessageRole = Literal["user", "assistant"]
AiProviderStatus = Literal["gemini_validated", "fallback_deterministic"]
BadgeTone = Literal["good", "moderate", "sensitive", "unhealthy", "info"]


class AiStructuredResponse(BaseModel):
    badge: str = Field(..., min_length=2, max_length=60)
    badge_tone: BadgeTone = "info"
    short_answer: str = Field(..., min_length=5, max_length=700)
    environmental_context: str = Field(..., min_length=5, max_length=700)
    recommended_actions: List[str] = Field(default_factory=list, min_length=1, max_length=6)
    why_it_matters: str = Field(..., min_length=5, max_length=700)
    follow_up_suggestions: List[str] = Field(default_factory=list, max_length=4)
    source_attribution: str = "Environmental telemetry"
    wellness_disclaimer: str = (
        "Environmental lifestyle guidance only; not medical advice."
    )


class ChatMessageItem(BaseModel):
    id: str
    role: ChatMessageRole
    content: str
    structured: Optional[AiStructuredResponse] = None
    ai_provider_status: Optional[AiProviderStatus] = None
    ai_model: Optional[str] = None
    created_at: datetime


class ConversationSummaryItem(BaseModel):
    id: str
    title: str
    location_name: str
    message_count: int
    last_message_preview: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    id: str
    user_id: str
    title: str
    location_name: str
    messages: List[ChatMessageItem]
    suggested_questions: List[str] = Field(default_factory=list)
    context_summary: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ChatPromptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=2, max_length=1500)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    lon: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location_name: Optional[str] = Field(default=None, min_length=2, max_length=120)

    @field_validator("message")
    @classmethod
    def strip_clean_message(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Please enter a clearer question (at least 2 characters).")
        return cleaned


class ConversationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2, max_length=80)


class ConversationRenameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=80)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Conversation title must be at least 2 characters.")
        return cleaned


class ChatTurnResponse(BaseModel):
    conversation: ConversationDetailResponse
    assistant_message: ChatMessageItem
    suggested_questions: List[str] = Field(default_factory=list)


class SuggestedQuestionsResponse(BaseModel):
    location_name: str
    data_quality: str
    context_summary: List[str]
    suggested_questions: List[str]


class GeminiChatStructuredSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    badge: str = Field(..., min_length=2, max_length=80)
    badge_tone: BadgeTone = "info"
    short_answer: str = Field(..., min_length=10, max_length=1200)
    environmental_context: str = Field(..., min_length=10, max_length=1200)
    recommended_actions: List[str] = Field(..., min_length=1, max_length=6)
    why_it_matters: str = Field(..., min_length=10, max_length=1200)
    follow_up_suggestions: List[str] = Field(default_factory=list, max_length=3)
