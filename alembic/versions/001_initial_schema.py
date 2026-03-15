"""Initial schema — all core tables for the adaptive learning system.

Revision ID: 001
Revises: None
Create Date: 2026-03-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Topics
    op.create_table(
        "topics",
        sa.Column("topic_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("topic_name", sa.String(255), nullable=False, unique=True),
        sa.Column("category", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # Users
    op.create_table(
        "users",
        sa.Column("user_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255)),
        sa.Column("iq_score", sa.Float),
        sa.Column("is_onboarded", sa.Boolean, default=False),
        sa.Column("pre_assessment_count", sa.Integer, default=0),
        sa.Column("total_quizzes_taken", sa.Integer, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.execute("ALTER TABLE users ADD COLUMN embedding vector(64)")
    op.create_index("idx_users_email", "users", ["email"])

    # Question Bank
    op.create_table(
        "question_bank",
        sa.Column("question_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("topic_id", UUID(as_uuid=True), sa.ForeignKey("topics.topic_id"), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("option_a", sa.Text, nullable=False),
        sa.Column("option_b", sa.Text, nullable=False),
        sa.Column("option_c", sa.Text, nullable=False),
        sa.Column("option_d", sa.Text, nullable=False),
        sa.Column("correct_option", sa.String(1), nullable=False),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("correct_option IN ('A','B','C','D')", name="ck_correct_option"),
        sa.CheckConstraint("level IN ('easy','medium','hard')", name="ck_level"),
    )
    op.create_index("idx_question_bank_topic", "question_bank", ["topic_id"])
    op.create_index("idx_question_bank_level", "question_bank", ["level"])

    # Personalized Question Bank
    op.create_table(
        "personalized_question_bank",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("topic_id", UUID(as_uuid=True), sa.ForeignKey("topics.topic_id"), nullable=False),
        sa.Column("question_id", UUID(as_uuid=True), sa.ForeignKey("question_bank.question_id"), nullable=False),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "question_id", name="uq_user_question"),
        sa.CheckConstraint("level IN ('easy','medium','hard')", name="ck_personalized_level"),
    )
    op.create_index("idx_pqb_user", "personalized_question_bank", ["user_id"])
    op.create_index("idx_pqb_topic", "personalized_question_bank", ["topic_id"])

    # Context Dataset
    op.create_table(
        "context_dataset",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("topic_id", UUID(as_uuid=True), sa.ForeignKey("topics.topic_id"), nullable=False),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("contextual_understanding", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "topic_id", name="uq_user_topic_context"),
    )
    op.execute("ALTER TABLE context_dataset ADD COLUMN context_embedding vector(64)")
    op.create_index("idx_ctx_user", "context_dataset", ["user_id"])
    op.create_index("idx_ctx_topic", "context_dataset", ["topic_id"])

    # Quiz Attempts
    op.create_table(
        "quiz_attempts",
        sa.Column("attempt_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("quiz_type", sa.String(20), nullable=False),
        sa.Column("total_questions", sa.Integer, nullable=False),
        sa.Column("correct_count", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("score_pct", sa.Float, nullable=False, server_default=sa.text("0.0")),
        sa.Column("difficulty_distribution", JSONB),
        sa.Column("topic_scores", JSONB),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quiz_type IN ('pre_assessment','regular')", name="ck_quiz_type"),
    )
    op.create_index("idx_attempts_user", "quiz_attempts", ["user_id"])

    # Quiz Responses
    op.create_table(
        "quiz_responses",
        sa.Column("response_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("attempt_id", UUID(as_uuid=True), sa.ForeignKey("quiz_attempts.attempt_id"), nullable=False),
        sa.Column("question_id", UUID(as_uuid=True), sa.ForeignKey("question_bank.question_id"), nullable=False),
        sa.Column("selected_option", sa.String(1)),
        sa.Column("is_correct", sa.Boolean, nullable=False),
        sa.Column("time_taken_ms", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("idx_responses_attempt", "quiz_responses", ["attempt_id"])

    # pgvector indexes for cosine similarity search
    op.execute("""
        CREATE INDEX idx_users_embedding ON users
        USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
    """)
    op.execute("""
        CREATE INDEX idx_context_embedding ON context_dataset
        USING ivfflat (context_embedding vector_cosine_ops) WITH (lists = 100)
    """)


def downgrade() -> None:
    op.drop_table("quiz_responses")
    op.drop_table("quiz_attempts")
    op.drop_table("context_dataset")
    op.drop_table("personalized_question_bank")
    op.drop_table("question_bank")
    op.drop_table("users")
    op.drop_table("topics")
    op.execute("DROP EXTENSION IF EXISTS vector")
