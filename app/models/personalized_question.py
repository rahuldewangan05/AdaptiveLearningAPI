import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class PersonalizedQuestionBank(Base, TimestampMixin):
    __tablename__ = "personalized_question_bank"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_user_question"),
        CheckConstraint("level IN ('easy','medium','hard')", name="ck_personalized_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.topic_id"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("question_bank.question_id"), nullable=False
    )
    level: Mapped[str] = mapped_column(String(10), nullable=False)

    user = relationship("User", back_populates="personalized_questions")
    topic = relationship("Topic")
    question = relationship("QuestionBank")
