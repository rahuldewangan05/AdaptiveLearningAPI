"""Builds and updates the contextual understanding dataset per user per topic.

Updated after every quiz attempt to keep the LLM context fresh.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.context import ContextDataset
from app.models.quiz_attempt import QuizAttempt
from app.models.question import Topic
from app.services.scoring_service import ScoringService

logger = structlog.get_logger()


class ContextService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def update_context_after_quiz(
        self, user_id: uuid.UUID, attempt: QuizAttempt
    ) -> list[ContextDataset]:
        """Rebuild context entries for every topic touched in this quiz attempt."""
        if not attempt.topic_scores:
            return []

        updated_contexts: list[ContextDataset] = []

        for topic_id_str, scores in attempt.topic_scores.items():
            topic_id = uuid.UUID(topic_id_str)

            history = await self._get_topic_history(user_id, topic_id)
            recent_scores = [h["accuracy"] for h in history]
            trend = ScoringService.compute_trend(recent_scores)

            accuracy = scores["correct"] / scores["total"] if scores["total"] > 0 else 0.0
            direction = ScoringService.compute_next_difficulty_direction(accuracy, trend)

            new_level = self._resolve_level(scores.get("level", "medium"), direction)

            contextual_data = {
                "latest_accuracy": round(accuracy, 3),
                "latest_correct": scores["correct"],
                "latest_total": scores["total"],
                "trend": trend,
                "direction": direction,
                "history": history[-10:],  # keep last 10 data points
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

            result = await self.db.execute(
                select(ContextDataset).where(
                    ContextDataset.user_id == user_id,
                    ContextDataset.topic_id == topic_id,
                )
            )
            ctx = result.scalar_one_or_none()

            if ctx:
                existing_history = ctx.contextual_understanding.get("history", [])
                existing_history.append(
                    {
                        "accuracy": round(accuracy, 3),
                        "quiz_attempt_id": str(attempt.attempt_id),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                contextual_data["history"] = existing_history[-10:]
                ctx.level = new_level
                ctx.contextual_understanding = contextual_data
            else:
                contextual_data["history"] = [
                    {
                        "accuracy": round(accuracy, 3),
                        "quiz_attempt_id": str(attempt.attempt_id),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                ]
                ctx = ContextDataset(
                    user_id=user_id,
                    topic_id=topic_id,
                    level=new_level,
                    contextual_understanding=contextual_data,
                )
                self.db.add(ctx)

            updated_contexts.append(ctx)

        await self.db.flush()
        logger.info("Context updated", user_id=str(user_id), topics_updated=len(updated_contexts))
        return updated_contexts

    async def get_user_context(self, user_id: uuid.UUID) -> list[dict]:
        """Fetch full context for a user across all topics — used by LLM."""
        result = await self.db.execute(
            select(ContextDataset, Topic)
            .join(Topic, ContextDataset.topic_id == Topic.topic_id)
            .where(ContextDataset.user_id == user_id)
        )
        rows = result.all()

        context_list = []
        for ctx, topic in rows:
            context_list.append(
                {
                    "topic_id": str(ctx.topic_id),
                    "topic_name": topic.topic_name,
                    "current_level": ctx.level,
                    "contextual_understanding": ctx.contextual_understanding,
                }
            )
        return context_list

    async def _get_topic_history(
        self, user_id: uuid.UUID, topic_id: uuid.UUID
    ) -> list[dict]:
        """Get historical accuracy for a user-topic pair from context dataset."""
        result = await self.db.execute(
            select(ContextDataset).where(
                ContextDataset.user_id == user_id,
                ContextDataset.topic_id == topic_id,
            )
        )
        ctx = result.scalar_one_or_none()
        if ctx and ctx.contextual_understanding:
            return ctx.contextual_understanding.get("history", [])
        return []

    @staticmethod
    def _resolve_level(current_level: str, direction: str) -> str:
        """Apply the direction adjustment to the current level.

        Never jumps more than one level at a time.
        """
        level_order = ["easy", "medium", "hard"]
        idx = level_order.index(current_level) if current_level in level_order else 1

        if direction == "harder":
            idx = min(idx + 1, 2)
        elif direction == "easier":
            idx = max(idx - 1, 0)

        return level_order[idx]
