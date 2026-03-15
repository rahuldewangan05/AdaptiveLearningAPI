import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Float, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.models.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    iq_score: Mapped[float | None] = mapped_column(Float)
    is_onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    pre_assessment_count: Mapped[int] = mapped_column(default=0)
    total_quizzes_taken: Mapped[int] = mapped_column(default=0)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.embedding_dimensions), nullable=True
    )

    quiz_attempts = relationship("QuizAttempt", back_populates="user", lazy="selectin")
    personalized_questions = relationship(
        "PersonalizedQuestionBank", back_populates="user", lazy="selectin"
    )
    contexts = relationship("ContextDataset", back_populates="user", lazy="selectin")
