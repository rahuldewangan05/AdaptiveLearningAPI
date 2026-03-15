import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.models.base import Base, TimestampMixin


class ContextDataset(Base, TimestampMixin):
    __tablename__ = "context_dataset"
    __table_args__ = (UniqueConstraint("user_id", "topic_id", name="uq_user_topic_context"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.topic_id"), nullable=False, index=True
    )
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    contextual_understanding: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    context_embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.embedding_dimensions), nullable=True
    )

    user = relationship("User", back_populates="contexts")
    topic = relationship("Topic")
