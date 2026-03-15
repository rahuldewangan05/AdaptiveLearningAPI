import uuid
from enum import Enum

from pydantic import BaseModel


class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class TopicCreate(BaseModel):
    topic_name: str
    category: str | None = None


class TopicResponse(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    category: str | None

    model_config = {"from_attributes": True}


class QuestionCreate(BaseModel):
    topic_id: uuid.UUID
    question: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str
    level: DifficultyLevel


class QuestionResponse(BaseModel):
    question_id: uuid.UUID
    question: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    topic_name: str
    level: str

    model_config = {"from_attributes": True}


class QuestionBankResponse(QuestionResponse):
    correct_option: str
    topic_id: uuid.UUID
    is_active: bool

    model_config = {"from_attributes": True}
