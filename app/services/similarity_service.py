"""Cosine similarity matching for bootstrapping new users from existing user profiles.

Uses pgvector for efficient nearest-neighbour search on user embeddings.
"""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.context import ContextDataset
from app.models.personalized_question import PersonalizedQuestionBank
from app.models.user import User

logger = structlog.get_logger()


class SimilarityService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_similar_users(
        self, user_embedding: list[float], top_k: int = 5
    ) -> list[dict]:
        """Find the most similar onboarded users using cosine distance (pgvector)."""
        query = text("""
            SELECT user_id, 1 - (embedding <=> :embedding::vector) AS similarity
            FROM users
            WHERE is_onboarded = true AND embedding IS NOT NULL
            ORDER BY embedding <=> :embedding::vector
            LIMIT :top_k
        """)
        result = await self.db.execute(
            query, {"embedding": str(user_embedding), "top_k": top_k}
        )
        rows = result.fetchall()
        return [{"user_id": row[0], "similarity": round(row[1], 4)} for row in rows]

    async def clone_personalization_from(
        self, source_user_id: uuid.UUID, target_user_id: uuid.UUID
    ) -> int:
        """Copy the personalized question bank from a similar user to the new user."""
        result = await self.db.execute(
            select(PersonalizedQuestionBank).where(
                PersonalizedQuestionBank.user_id == source_user_id
            )
        )
        source_rows = result.scalars().all()
        count = 0
        for row in source_rows:
            new_entry = PersonalizedQuestionBank(
                user_id=target_user_id,
                topic_id=row.topic_id,
                question_id=row.question_id,
                level=row.level,
            )
            self.db.add(new_entry)
            count += 1

        await self.db.flush()
        logger.info(
            "Cloned personalization",
            source=str(source_user_id),
            target=str(target_user_id),
            count=count,
        )
        return count

    async def clone_context_from(
        self, source_user_id: uuid.UUID, target_user_id: uuid.UUID
    ) -> int:
        """Bootstrap the context dataset for a new user from a similar user's context."""
        result = await self.db.execute(
            select(ContextDataset).where(ContextDataset.user_id == source_user_id)
        )
        source_contexts = result.scalars().all()
        count = 0
        for ctx in source_contexts:
            new_ctx = ContextDataset(
                user_id=target_user_id,
                topic_id=ctx.topic_id,
                level=ctx.level,
                contextual_understanding={
                    **ctx.contextual_understanding,
                    "cloned_from": str(source_user_id),
                    "history": [],  # start fresh history for the new user
                },
            )
            self.db.add(new_ctx)
            count += 1

        await self.db.flush()
        logger.info(
            "Cloned context",
            source=str(source_user_id),
            target=str(target_user_id),
            count=count,
        )
        return count

    async def bootstrap_new_user(self, user: User) -> bool:
        """Full bootstrapping pipeline: find similar user → clone personalization + context."""
        if user.embedding is None:
            logger.warning("Cannot bootstrap user without embedding", user_id=str(user.user_id))
            return False

        similar_users = await self.find_similar_users(user.embedding, top_k=3)
        if not similar_users:
            logger.info("No similar users found, will use default levels", user_id=str(user.user_id))
            return False

        best_match = similar_users[0]
        source_id = best_match["user_id"]
        logger.info(
            "Bootstrapping from similar user",
            user_id=str(user.user_id),
            source_id=str(source_id),
            similarity=best_match["similarity"],
        )

        await self.clone_personalization_from(source_id, user.user_id)
        await self.clone_context_from(source_id, user.user_id)
        return True
