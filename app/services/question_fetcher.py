"""Fetches questions from the personalized_question_bank based on an LLM/rule-based composition plan."""

from __future__ import annotations

import random
import uuid

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.personalized_question import PersonalizedQuestionBank
from app.models.question import QuestionBank, Topic
from app.models.quiz_attempt import QuizResponse
from app.schemas.quiz import QuizComposition, QuizQuestionItem, TopicComposition

logger = structlog.get_logger()


class QuestionFetcher:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def fetch_questions(
        self,
        user_id: uuid.UUID,
        composition: QuizComposition,
    ) -> list[QuizQuestionItem]:
        """Translate a quiz composition plan into actual questions.

        Tries to avoid questions the user has already answered recently.
        Falls back to the global question_bank when the personalized bank
        doesn't have enough questions at the requested level.
        """
        all_questions: list[QuizQuestionItem] = []
        recently_seen = await self._get_recently_seen_question_ids(user_id, limit=100)

        for item in composition.quiz_composition:
            questions = await self._fetch_for_slot(user_id, item, recently_seen)
            all_questions.extend(questions)

        random.shuffle(all_questions)
        logger.info(
            "Questions fetched",
            user_id=str(user_id),
            total=len(all_questions),
            requested=composition.total_questions,
        )
        return all_questions

    async def _fetch_for_slot(
        self,
        user_id: uuid.UUID,
        slot: TopicComposition,
        recently_seen: set[uuid.UUID],
    ) -> list[QuizQuestionItem]:
        """Fetch questions for a single topic-level slot in the composition."""
        query = (
            select(QuestionBank, Topic.topic_name)
            .join(
                PersonalizedQuestionBank,
                (PersonalizedQuestionBank.question_id == QuestionBank.question_id)
                & (PersonalizedQuestionBank.user_id == user_id),
            )
            .join(Topic, QuestionBank.topic_id == Topic.topic_id)
            .where(
                PersonalizedQuestionBank.topic_id == slot.topic_id,
                PersonalizedQuestionBank.level == slot.level.value,
                QuestionBank.is_active.is_(True),
            )
        )

        if recently_seen:
            query = query.where(QuestionBank.question_id.notin_(recently_seen))

        query = query.order_by(func.random()).limit(slot.count)

        result = await self.db.execute(query)
        rows = result.all()

        items = [
            QuizQuestionItem(
                question_id=q.question_id,
                question=q.question,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                topic_name=topic_name,
                level=slot.level.value,
            )
            for q, topic_name in rows
        ]

        shortfall = slot.count - len(items)
        if shortfall > 0:
            logger.warning(
                "Insufficient personalized questions, falling back to question_bank",
                topic_id=str(slot.topic_id),
                level=slot.level.value,
                shortfall=shortfall,
            )
            items.extend(
                await self._fallback_fetch(slot.topic_id, slot.level.value, shortfall, recently_seen)
            )

        return items

    async def _fallback_fetch(
        self,
        topic_id: uuid.UUID,
        level: str,
        count: int,
        recently_seen: set[uuid.UUID],
    ) -> list[QuizQuestionItem]:
        """Fallback: fetch directly from the global question_bank."""
        query = (
            select(QuestionBank, Topic.topic_name)
            .join(Topic, QuestionBank.topic_id == Topic.topic_id)
            .where(
                QuestionBank.topic_id == topic_id,
                QuestionBank.level == level,
                QuestionBank.is_active.is_(True),
            )
        )
        if recently_seen:
            query = query.where(QuestionBank.question_id.notin_(recently_seen))

        query = query.order_by(func.random()).limit(count)
        result = await self.db.execute(query)
        rows = result.all()

        return [
            QuizQuestionItem(
                question_id=q.question_id,
                question=q.question,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                topic_name=topic_name,
                level=level,
            )
            for q, topic_name in rows
        ]

    async def _get_recently_seen_question_ids(
        self, user_id: uuid.UUID, limit: int = 100
    ) -> set[uuid.UUID]:
        """Get question IDs the user has seen in recent quizzes to avoid repetition."""
        from app.models.quiz_attempt import QuizAttempt

        subq = (
            select(QuizResponse.question_id)
            .join(QuizAttempt, QuizResponse.attempt_id == QuizAttempt.attempt_id)
            .where(QuizAttempt.user_id == user_id)
            .order_by(QuizAttempt.completed_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(subq)
        return {row[0] for row in result.fetchall()}
