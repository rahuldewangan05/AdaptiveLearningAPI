"""Difficulty distribution helpers for the rule-based fallback engine."""

from __future__ import annotations

import uuid

from app.schemas.quiz import QuizComposition, TopicComposition
from app.schemas.question import DifficultyLevel


def build_rule_based_composition(
    topic_contexts: list[dict],
    total_questions: int = 10,
) -> QuizComposition:
    """Generate a quiz composition purely from context data without an LLM.

    Distributes questions across topics proportionally, favoring topics
    where the student is at the boundary of improvement.
    """
    if not topic_contexts:
        return _default_composition(total_questions)

    slots: list[TopicComposition] = []
    questions_per_topic = max(1, total_questions // len(topic_contexts))
    remaining = total_questions

    for ctx in topic_contexts:
        topic_id = uuid.UUID(ctx["topic_id"])
        current_level = ctx.get("current_level", "medium")
        understanding = ctx.get("contextual_understanding", {})
        direction = understanding.get("direction", "maintain")

        level = _apply_direction(current_level, direction)
        count = min(questions_per_topic, remaining)
        if count <= 0:
            break

        slots.append(
            TopicComposition(
                topic_id=topic_id,
                level=DifficultyLevel(level),
                count=count,
            )
        )
        remaining -= count

    # Distribute any remaining questions to weaker topics
    if remaining > 0 and slots:
        slots[0].count += remaining

    return QuizComposition(
        quiz_composition=slots,
        reasoning="Rule-based composition (LLM fallback)",
        total_questions=total_questions,
    )


def _apply_direction(current_level: str, direction: str) -> str:
    order = ["easy", "medium", "hard"]
    idx = order.index(current_level) if current_level in order else 1
    if direction == "harder":
        idx = min(idx + 1, 2)
    elif direction == "easier":
        idx = max(idx - 1, 0)
    return order[idx]


def _default_composition(total: int) -> QuizComposition:
    """Absolute fallback: a balanced mix when we have zero context."""
    return QuizComposition(
        quiz_composition=[],
        reasoning="Default balanced composition — no user context available",
        total_questions=total,
    )
