import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    display_name: str | None = None


class UserResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str | None
    iq_score: float | None
    is_onboarded: bool
    pre_assessment_count: int
    total_quizzes_taken: int
    created_at: datetime

    model_config = {"from_attributes": True}


class UserProfile(UserResponse):
    topic_strengths: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of topic_name to perceived difficulty level",
    )
    recent_performance: list[dict] = Field(default_factory=list)
