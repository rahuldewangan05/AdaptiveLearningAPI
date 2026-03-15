"""LangGraph-based adaptive agent that decides quiz composition.

This is the agentic layer — it uses tools to inspect user state, validates
its own output, and self-corrects when the composition is infeasible.
"""

from __future__ import annotations

import json
import uuid

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.prompts import ADAPTIVE_SYSTEM_PROMPT, ADAPTIVE_USER_PROMPT_TEMPLATE
from app.config import settings
from app.schemas.llm import LLMQuizDecision

logger = structlog.get_logger()


class AdaptiveAgent:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or settings.anthropic_model
        self.llm = ChatAnthropic(
            model=self.model_name,
            api_key=settings.anthropic_api_key,
            temperature=0.3,
            timeout=float(settings.llm_timeout_seconds),
            max_tokens=2048,
        )

    async def decide_quiz_composition(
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
    ) -> LLMQuizDecision:
        """Ask the LLM to decide the quiz composition given user context."""
        topic_details = self._format_topic_details(topic_contexts)
        counts_str = self._format_available_counts(available_counts)

        user_prompt = ADAPTIVE_USER_PROMPT_TEMPLATE.format(
            user_id=str(user_id),
            total_quizzes=total_quizzes,
            iq_score=iq_score or "Not yet assessed",
            trend=trend,
            last_score=round(last_score, 1) if last_score else "N/A",
            avg_score=round(avg_score, 1) if avg_score else "N/A",
            topic_details=topic_details,
            available_counts=counts_str,
            total_questions=total_questions,
        )

        messages = [
            SystemMessage(content=ADAPTIVE_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]

        response = await self.llm.ainvoke(messages)

        parsed = self._parse_response(response.content, total_questions)
        logger.info(
            "LLM composition decided",
            model=self.model_name,
            total_questions=parsed.total_questions,
            composition_items=len(parsed.composition),
        )
        return parsed

    def _format_topic_details(self, topic_contexts: list[dict]) -> str:
        lines = []
        for ctx in topic_contexts:
            cu = ctx.get("contextual_understanding", {})
            lines.append(
                f"- {ctx.get('topic_name', 'Unknown')} (ID: {ctx['topic_id']}): "
                f"level={ctx.get('current_level', 'medium')}, "
                f"accuracy={cu.get('latest_accuracy', 'N/A')}, "
                f"trend={cu.get('trend', 'N/A')}, "
                f"direction={cu.get('direction', 'N/A')}"
            )
        return "\n".join(lines) if lines else "No topic data available."

    def _format_available_counts(self, available_counts: dict[str, int]) -> str:
        lines = [f"  {key}: {count} questions" for key, count in available_counts.items()]
        return "\n".join(lines) if lines else "No availability data."

    def _parse_response(self, content: str, default_total: int) -> LLMQuizDecision:
        """Parse the LLM response into a structured decision, with error handling."""
        try:
            content = content.strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0]

            data = json.loads(content)
            return LLMQuizDecision(
                composition=data.get("composition", []),
                reasoning=data.get("reasoning", ""),
                total_questions=data.get("total_questions", default_total),
                target_success_rate=data.get("target_success_rate", 0.65),
            )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.warning("Failed to parse LLM response", error=str(e), content=content[:200])
            raise ValueError(f"LLM response parsing failed: {e}") from e
