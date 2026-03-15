"""Manages the personalized_question_bank — re-evaluates topic difficulty levels per user.

Triggered every N quizzes (configurable via settings.personalization_update_interval).
"""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.context import ContextDataset
from app.models.personalized_question import PersonalizedQuestionBank
from app.models.question import QuestionBank
from app.models.user import User

logger = structlog.get_logger()


class PersonalizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def should_update(self, user_id: uuid.UUID) -> bool:
        """Check if the user has crossed the quiz threshold for a personalization refresh."""
        result = await self.db.execute(select(User).where(User.user_id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            return False
        return user.total_quizzes_taken % settings.personalization_update_interval == 0

    async def update_personalized_bank(self, user_id: uuid.UUID) -> int:
        """Re-map every question's difficulty level based on the user's current context.

        For each topic the user has context for, fetch the current perceived level
        and assign all questions for that topic to the personalized level.
        Questions in topics without context retain the default question_bank level.
        """
        context_result = await self.db.execute(
            select(ContextDataset).where(ContextDataset.user_id == user_id)
        )
        contexts = {ctx.topic_id: ctx.level for ctx in context_result.scalars().all()}

        if not contexts:
            logger.info("No context found, skipping personalization", user_id=str(user_id))
            return 0

        await self.db.execute(
            delete(PersonalizedQuestionBank).where(
                PersonalizedQuestionBank.user_id == user_id
            )
        )

        questions_result = await self.db.execute(
            select(QuestionBank).where(QuestionBank.is_active.is_(True))
        )
        questions = questions_result.scalars().all()

        count = 0
        for q in questions:
            personalized_level = contexts.get(q.topic_id, q.level)
            entry = PersonalizedQuestionBank(
                user_id=user_id,
                topic_id=q.topic_id,
                question_id=q.question_id,
                level=personalized_level,
            )
            self.db.add(entry)
            count += 1

        await self.db.flush()
        logger.info(
            "Personalized bank updated",
            user_id=str(user_id),
            questions_mapped=count,
            topics_with_context=len(contexts),
        )
        return count

    async def initialize_default_bank(self, user_id: uuid.UUID) -> int:
        """Create the initial personalized bank using default question_bank levels.

        Used when no similar users exist and no context is available yet.
        """
        questions_result = await self.db.execute(
            select(QuestionBank).where(QuestionBank.is_active.is_(True))
        )
        questions = questions_result.scalars().all()

        count = 0
        for q in questions:
            entry = PersonalizedQuestionBank(
                user_id=user_id,
                topic_id=q.topic_id,
                question_id=q.question_id,
                level=q.level,
            )
            self.db.add(entry)
            count += 1

        await self.db.flush()
        logger.info(
            "Default personalized bank initialized",
            user_id=str(user_id),
            questions_mapped=count,
        )
        return count
