"""Quiz generation orchestrator — the main service that ties everything together.

Flow:
  1. Fetch user context from context_dataset
  2. Compute available question counts
  3. Ask LLM (with fallbacks) for quiz composition
  4. Fetch questions from personalized_question_bank
  5. Return structured quiz JSON
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone

import redis.asyncio as aioredis
import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.personalized_question import PersonalizedQuestionBank
from app.models.question import QuestionBank, Topic
from app.models.quiz_attempt import QuizAttempt
from app.models.user import User
from app.schemas.quiz import (
    AnswerItem,
    QuizComposition,
    QuizGenerateResponse,
    QuizQuestionItem,
    QuizSubmitResponse,
    QuizResultItem,
)
from app.services.context_service import ContextService
from app.services.llm_service import LLMService
from app.services.personalization_service import PersonalizationService
from app.services.question_fetcher import QuestionFetcher
from app.services.scoring_service import ScoringService

logger = structlog.get_logger()


class QuizService:
    def __init__(self, db: AsyncSession, redis_client: aioredis.Redis | None = None):
        self.db = db
        self.scoring = ScoringService(db)
        self.context = ContextService(db)
        self.personalization = PersonalizationService(db)
        self.fetcher = QuestionFetcher(db)
        self.llm = LLMService(redis_client)

    async def generate_quiz(
        self, user_id: uuid.UUID, total_questions: int | None = None
    ) -> QuizGenerateResponse:
        total_questions = total_questions or settings.quiz_default_question_count

        user = await self._get_user(user_id)
        if not user.is_onboarded:
            return await self._generate_pre_assessment(user, total_questions)

        topic_contexts = await self.context.get_user_context(user_id)
        available_counts = await self._get_available_counts(user_id)

        recent_scores = await self._get_recent_scores(user_id, limit=5)
        trend = ScoringService.compute_trend(recent_scores)
        last_score = recent_scores[-1] if recent_scores else None
        avg_score = sum(recent_scores) / len(recent_scores) if recent_scores else None

        composition = await self.llm.get_quiz_composition(
            user_id=user_id,
            total_quizzes=user.total_quizzes_taken,
            iq_score=user.iq_score,
            trend=trend,
            last_score=last_score,
            avg_score=avg_score,
            topic_contexts=topic_contexts,
            available_counts=available_counts,
            total_questions=total_questions,
        )

        if not composition.quiz_composition:
            questions = await self._fallback_random_questions(user_id, total_questions)
        else:
            questions = await self.fetcher.fetch_questions(user_id, composition)

        quiz_id = uuid.uuid4()
        difficulty_dist = self._compute_difficulty_distribution(questions)
        topics_covered = list({q.topic_name for q in questions})

        return QuizGenerateResponse(
            quiz_id=quiz_id,
            user_id=user_id,
            total_questions=len(questions),
            questions=questions,
            metadata={
                "difficulty_distribution": difficulty_dist,
                "topics_covered": topics_covered,
                "composition_reasoning": composition.reasoning,
            },
        )

    async def submit_quiz(
        self,
        user_id: uuid.UUID,
        quiz_id: uuid.UUID,
        answers: list[AnswerItem],
        quiz_type: str = "regular",
    ) -> QuizSubmitResponse:
        attempt = await self.scoring.grade_quiz(user_id, quiz_id, answers, quiz_type)

        await self.context.update_context_after_quiz(user_id, attempt)

        if await self.personalization.should_update(user_id):
            await self.personalization.update_personalized_bank(user_id)
            logger.info("Personalization updated after quiz", user_id=str(user_id))

        results = [
            QuizResultItem(
                question_id=r.question_id,
                selected_option=r.selected_option,
                correct_option=next(
                    (a.selected_option for a in answers if a.question_id == r.question_id),
                    "",
                ),
                is_correct=r.is_correct,
            )
            for r in attempt.responses
        ]

        # Fetch correct answers for the result
        from app.models.question import QuestionBank as QB
        q_ids = [r.question_id for r in attempt.responses]
        q_result = await self.db.execute(select(QB).where(QB.question_id.in_(q_ids)))
        correct_map = {q.question_id: q.correct_option for q in q_result.scalars().all()}

        results = [
            QuizResultItem(
                question_id=r.question_id,
                selected_option=r.selected_option,
                correct_option=correct_map.get(r.question_id, ""),
                is_correct=r.is_correct,
            )
            for r in attempt.responses
        ]

        return QuizSubmitResponse(
            attempt_id=attempt.attempt_id,
            user_id=user_id,
            total_questions=attempt.total_questions,
            correct_count=attempt.correct_count,
            score_pct=attempt.score_pct,
            results=results,
            topic_scores=attempt.topic_scores or {},
            difficulty_distribution=attempt.difficulty_distribution or {},
            completed_at=attempt.completed_at or datetime.now(timezone.utc),
        )

    async def _generate_pre_assessment(
        self, user: User, total_questions: int
    ) -> QuizGenerateResponse:
        """Generate a balanced pre-assessment quiz using default question_bank levels."""
        result = await self.db.execute(
            select(QuestionBank, Topic.topic_name)
            .join(Topic, QuestionBank.topic_id == Topic.topic_id)
            .where(QuestionBank.is_active.is_(True))
            .order_by(func.random())
            .limit(total_questions)
        )
        rows = result.all()

        questions = [
            QuizQuestionItem(
                question_id=q.question_id,
                question=q.question,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                topic_name=topic_name,
                level=q.level,
            )
            for q, topic_name in rows
        ]

        quiz_id = uuid.uuid4()
        return QuizGenerateResponse(
            quiz_id=quiz_id,
            user_id=user.user_id,
            total_questions=len(questions),
            questions=questions,
            metadata={
                "quiz_type": "pre_assessment",
                "assessment_number": user.pre_assessment_count + 1,
                "assessments_remaining": max(
                    0, settings.pre_assessment_count - user.pre_assessment_count - 1
                ),
            },
        )

    async def _get_user(self, user_id: uuid.UUID) -> User:
        result = await self.db.execute(select(User).where(User.user_id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User {user_id} not found")
        return user

    async def _get_available_counts(self, user_id: uuid.UUID) -> dict[str, int]:
        """Get count of available questions per topic-level in the personalized bank."""
        result = await self.db.execute(
            select(
                PersonalizedQuestionBank.topic_id,
                PersonalizedQuestionBank.level,
                func.count(PersonalizedQuestionBank.question_id),
            )
            .where(PersonalizedQuestionBank.user_id == user_id)
            .group_by(PersonalizedQuestionBank.topic_id, PersonalizedQuestionBank.level)
        )
        counts: dict[str, int] = {}
        for topic_id, level, count in result.all():
            counts[f"{topic_id}_{level}"] = count
        return counts

    async def _get_recent_scores(
        self, user_id: uuid.UUID, limit: int = 5
    ) -> list[float]:
        result = await self.db.execute(
            select(QuizAttempt.score_pct)
            .where(QuizAttempt.user_id == user_id, QuizAttempt.quiz_type == "regular")
            .order_by(QuizAttempt.completed_at.desc())
            .limit(limit)
        )
        scores = [row[0] for row in result.fetchall()]
        scores.reverse()  # oldest first
        return scores

    async def _fallback_random_questions(
        self, user_id: uuid.UUID, total: int
    ) -> list[QuizQuestionItem]:
        """Absolute fallback: random questions from the global bank."""
        result = await self.db.execute(
            select(QuestionBank, Topic.topic_name)
            .join(Topic, QuestionBank.topic_id == Topic.topic_id)
            .where(QuestionBank.is_active.is_(True))
            .order_by(func.random())
            .limit(total)
        )
        return [
            QuizQuestionItem(
                question_id=q.question_id,
                question=q.question,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                topic_name=topic_name,
                level=q.level,
            )
            for q, topic_name in result.all()
        ]

    @staticmethod
    def _compute_difficulty_distribution(questions: list[QuizQuestionItem]) -> dict[str, int]:
        dist: dict[str, int] = defaultdict(int)
        for q in questions:
            dist[q.level] += 1
        return dict(dist)
