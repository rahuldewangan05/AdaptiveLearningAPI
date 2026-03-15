import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.question import DifficultyLevel, QuestionResponse


class QuizGenerateRequest(BaseModel):
    user_id: uuid.UUID


class QuizQuestionItem(BaseModel):
    """A single question presented to the student (no correct answer exposed)."""
    question_id: uuid.UUID
    question: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    topic_name: str
    level: str


class QuizGenerateResponse(BaseModel):
    quiz_id: uuid.UUID
    user_id: uuid.UUID
    total_questions: int
    questions: list[QuizQuestionItem]
    metadata: dict = Field(default_factory=dict)


class AnswerItem(BaseModel):
    question_id: uuid.UUID
    selected_option: str = Field(pattern=r"^[ABCD]$")
    time_taken_ms: int | None = None


class QuizSubmitRequest(BaseModel):
    user_id: uuid.UUID
    quiz_id: uuid.UUID
    answers: list[AnswerItem]


class QuizResultItem(BaseModel):
    question_id: uuid.UUID
    selected_option: str | None
    correct_option: str
    is_correct: bool


class QuizSubmitResponse(BaseModel):
    attempt_id: uuid.UUID
    user_id: uuid.UUID
    total_questions: int
    correct_count: int
    score_pct: float
    results: list[QuizResultItem]
    topic_scores: dict
    difficulty_distribution: dict
    completed_at: datetime


class TopicComposition(BaseModel):
    topic_id: uuid.UUID
    level: DifficultyLevel
    count: int


class QuizComposition(BaseModel):
    """LLM-generated quiz composition plan."""
    quiz_composition: list[TopicComposition]
    reasoning: str = ""
    total_questions: int = 10
