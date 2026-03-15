"""Grades quiz submissions and computes per-topic performance analytics."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.question import QuestionBank
from app.models.quiz_attempt import QuizAttempt, QuizResponse
from app.models.user import User
from app.schemas.quiz import AnswerItem

logger = structlog.get_logger()


class ScoringService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def grade_quiz(
        self,
        user_id: uuid.UUID,
        attempt_id: uuid.UUID,
        answers: list[AnswerItem],
        quiz_type: str = "regular",
    ) -> QuizAttempt:
        question_ids = [a.question_id for a in answers]
        result = await self.db.execute(
            select(QuestionBank).where(QuestionBank.question_id.in_(question_ids))
        )
        questions_by_id = {q.question_id: q for q in result.scalars().all()}

        correct_count = 0
        topic_scores: dict[str, dict] = {}
        difficulty_dist: dict[str, int] = {"easy": 0, "medium": 0, "hard": 0}
        responses: list[QuizResponse] = []

        for answer in answers:
            question = questions_by_id.get(answer.question_id)
            if question is None:
                logger.warning("Question not found during grading", question_id=str(answer.question_id))
                continue

            is_correct = answer.selected_option == question.correct_option
            if is_correct:
                correct_count += 1

            difficulty_dist[question.level] = difficulty_dist.get(question.level, 0) + 1

            tid = str(question.topic_id)
            if tid not in topic_scores:
                topic_scores[tid] = {"correct": 0, "total": 0, "level": question.level}
            topic_scores[tid]["total"] += 1
            if is_correct:
                topic_scores[tid]["correct"] += 1

            responses.append(
                QuizResponse(
                    attempt_id=attempt_id,
                    question_id=answer.question_id,
                    selected_option=answer.selected_option,
                    is_correct=is_correct,
                    time_taken_ms=answer.time_taken_ms,
                )
            )

        total = len(answers)
        score_pct = (correct_count / total * 100) if total > 0 else 0.0
        now = datetime.now(timezone.utc)

        attempt = QuizAttempt(
            attempt_id=attempt_id,
            user_id=user_id,
            quiz_type=quiz_type,
            total_questions=total,
            correct_count=correct_count,
            score_pct=round(score_pct, 2),
            difficulty_distribution=difficulty_dist,
            topic_scores=topic_scores,
            started_at=now,
            completed_at=now,
        )
        self.db.add(attempt)
        for resp in responses:
            self.db.add(resp)

        user_result = await self.db.execute(select(User).where(User.user_id == user_id))
        user = user_result.scalar_one_or_none()
        if user:
            user.total_quizzes_taken += 1
            if quiz_type == "pre_assessment":
                user.pre_assessment_count += 1

        await self.db.flush()
        logger.info(
            "Quiz graded",
            user_id=str(user_id),
            score_pct=score_pct,
            correct=correct_count,
            total=total,
        )
        return attempt

    @staticmethod
    def compute_next_difficulty_direction(
        accuracy: float, trend: str
    ) -> str:
        """Deterministic difficulty adjustment — the rule-based fallback core.

        Returns one of: "harder", "maintain", "easier".

        The ZPD (Zone of Proximal Development) sweet spot is 60-70% accuracy.
        """
        if accuracy >= 0.80 and trend in ("improving", "stable"):
            return "harder"
        if accuracy >= 0.60:
            return "maintain"
        if accuracy >= 0.40 and trend == "improving":
            return "maintain"
        return "easier"

    @staticmethod
    def compute_trend(recent_scores: list[float]) -> str:
        """Compute performance trend from recent quiz score percentages."""
        if len(recent_scores) < 2:
            return "stable"

        diffs = [recent_scores[i] - recent_scores[i - 1] for i in range(1, len(recent_scores))]
        avg_diff = sum(diffs) / len(diffs)

        if avg_diff > 3.0:
            return "improving"
        if avg_diff < -3.0:
            return "declining"
        return "stable"
