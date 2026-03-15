"""LangChain tools that the adaptive agent can use to inspect user state."""

from __future__ import annotations

import uuid
from typing import Annotated

from langchain_core.tools import tool


@tool
def get_performance_summary(
    topic_performance: Annotated[list[dict], "List of per-topic performance dicts"],
) -> str:
    """Analyze topic performance and identify strengths and weaknesses."""
    if not topic_performance:
        return "No performance data available."

    strong = []
    weak = []
    for tp in topic_performance:
        name = tp.get("topic_name", "unknown")
        acc = tp.get("contextual_understanding", {}).get("latest_accuracy", 0)
        if acc >= 0.7:
            strong.append(f"{name} ({acc:.0%})")
        elif acc < 0.5:
            weak.append(f"{name} ({acc:.0%})")

    summary_parts = []
    if strong:
        summary_parts.append(f"Strong topics: {', '.join(strong)}")
    if weak:
        summary_parts.append(f"Weak topics: {', '.join(weak)}")
    if not summary_parts:
        summary_parts.append("All topics at moderate level")

    return "; ".join(summary_parts)


@tool
def validate_composition(
    composition: Annotated[list[dict], "Proposed quiz composition"],
    available_counts: Annotated[dict, "Available questions per topic-level"],
) -> str:
    """Validate that a proposed composition can be fulfilled by available questions."""
    issues = []
    for item in composition:
        key = f"{item['topic_id']}_{item['level']}"
        available = available_counts.get(key, 0)
        requested = item.get("count", 0)
        if requested > available:
            issues.append(
                f"Topic {item['topic_id']} level {item['level']}: "
                f"requested {requested} but only {available} available"
            )

    if issues:
        return "ISSUES FOUND:\n" + "\n".join(issues)
    return "Composition is valid — all questions are available."
