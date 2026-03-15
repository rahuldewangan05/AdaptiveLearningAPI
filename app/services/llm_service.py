"""LLM orchestration service with multi-level fallback chain.

Fallback order:
  1. Primary LLM (Claude Sonnet via agentic layer)
  2. Fallback LLM (Claude Haiku, simpler/faster)
  3. Rule-based engine (deterministic, no LLM)
  4. Cached last successful composition
  5. Default balanced quiz
"""

from __future__ import annotations

import json
import uuid

import redis.asyncio as aioredis
import structlog

from app.agents.adaptive_agent import AdaptiveAgent
from app.config import settings
from app.schemas.llm import LLMQuizDecision
from app.schemas.question import DifficultyLevel
from app.schemas.quiz import QuizComposition, TopicComposition
from app.utils.difficulty import build_rule_based_composition
from app.utils.fallbacks import CircuitBreaker, execute_with_timeout

logger = structlog.get_logger()

_primary_breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=60.0)
_fallback_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0)

CACHE_KEY_PREFIX = "quiz_composition:"
CACHE_TTL = 3600  # 1 hour


class LLMService:
    def __init__(self, redis_client: aioredis.Redis | None = None):
        self.redis = redis_client
        self.primary_agent = AdaptiveAgent(model_name=settings.anthropic_model)
        self.fallback_agent = AdaptiveAgent(model_name=settings.anthropic_fallback_model)

    async def get_quiz_composition(
        self,
        user_id: uuid.UUID,
        total_quizzes: int,
        iq_score: float | None,
        trend: str,
        last_score: float | None,
        avg_score: float | None,
        topic_contexts: list[dict],
        available_counts: dict[str, int],
        total_questions: int = 10,
    ) -> QuizComposition:
        """Run through the fallback chain to produce a quiz composition."""
        kwargs = dict(
            user_id=user_id,
            total_quizzes=total_quizzes,
            iq_score=iq_score,
            trend=trend,
            last_score=last_score,
            avg_score=avg_score,
            topic_contexts=topic_contexts,
            available_counts=available_counts,
            total_questions=total_questions,
        )

        # Level 1: Primary LLM
        if _primary_breaker.is_available:
            try:
                decision = await execute_with_timeout(
                    self.primary_agent.decide_quiz_composition(**kwargs),
                    timeout=settings.llm_timeout_seconds,
                )
                comp = self._decision_to_composition(decision)
                _primary_breaker.record_success()
                await self._cache_composition(user_id, comp)
                logger.info("Quiz composition from primary LLM", user_id=str(user_id))
                return comp
            except Exception as e:
                _primary_breaker.record_failure()
                logger.warning("Primary LLM failed", error=str(e))

        # Level 2: Fallback LLM
        if _fallback_breaker.is_available:
            try:
                decision = await execute_with_timeout(
                    self.fallback_agent.decide_quiz_composition(**kwargs),
                    timeout=settings.llm_timeout_seconds - 2,
                )
                comp = self._decision_to_composition(decision)
                _fallback_breaker.record_success()
                await self._cache_composition(user_id, comp)
                logger.info("Quiz composition from fallback LLM", user_id=str(user_id))
                return comp
            except Exception as e:
                _fallback_breaker.record_failure()
                logger.warning("Fallback LLM failed", error=str(e))

        # Level 3: Rule-based engine
        try:
            comp = build_rule_based_composition(topic_contexts, total_questions)
            if comp.quiz_composition:
                await self._cache_composition(user_id, comp)
                logger.info("Quiz composition from rule-based engine", user_id=str(user_id))
                return comp
        except Exception as e:
            logger.warning("Rule-based engine failed", error=str(e))

        # Level 4: Cached last successful composition
        cached = await self._get_cached_composition(user_id)
        if cached:
            logger.info("Quiz composition from cache", user_id=str(user_id))
            return cached

        # Level 5: Default balanced quiz
        logger.warning("All strategies failed, using default composition", user_id=str(user_id))
        return QuizComposition(
            quiz_composition=[],
            reasoning="All generation strategies failed — using default balanced distribution",
            total_questions=total_questions,
        )

    def _decision_to_composition(self, decision: LLMQuizDecision) -> QuizComposition:
        slots = []
        for item in decision.composition:
            slots.append(
                TopicComposition(
                    topic_id=uuid.UUID(item["topic_id"]),
                    level=DifficultyLevel(item["level"]),
                    count=item["count"],
                )
            )
        return QuizComposition(
            quiz_composition=slots,
            reasoning=decision.reasoning,
            total_questions=decision.total_questions,
        )

    async def _cache_composition(self, user_id: uuid.UUID, comp: QuizComposition) -> None:
        if self.redis is None:
            return
        try:
            key = f"{CACHE_KEY_PREFIX}{user_id}"
            await self.redis.setex(key, CACHE_TTL, comp.model_dump_json())
        except Exception:
            logger.debug("Failed to cache composition")

    async def _get_cached_composition(self, user_id: uuid.UUID) -> QuizComposition | None:
        if self.redis is None:
            return None
        try:
            key = f"{CACHE_KEY_PREFIX}{user_id}"
            data = await self.redis.get(key)
            if data:
                return QuizComposition.model_validate_json(data)
        except Exception:
            logger.debug("Failed to read cached composition")
        return None
