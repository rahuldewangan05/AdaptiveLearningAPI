import uuid

from pydantic import BaseModel


class UserContextSummary(BaseModel):
    """Structured context sent to the LLM about a user's performance."""
    user_id: uuid.UUID
    is_onboarded: bool
    total_quizzes_taken: int
    iq_score: float | None
    topic_performance: list[dict]
    recent_trend: str  # "improving", "stable", "declining"
    last_quiz_score_pct: float | None
    avg_score_pct: float | None
    weak_topics: list[str]
    strong_topics: list[str]


class LLMQuizDecision(BaseModel):
    """Structured output expected from the LLM."""
    composition: list[dict]  # [{"topic_id": "...", "level": "easy", "count": 3}, ...]
    reasoning: str
    total_questions: int
    target_success_rate: float  # 0.0 - 1.0
