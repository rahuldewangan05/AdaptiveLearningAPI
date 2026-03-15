"""Unit tests for the rule-based difficulty composition engine."""

import uuid

import pytest

from app.utils.difficulty import build_rule_based_composition


class TestBuildRuleBasedComposition:
    def test_empty_context_returns_default(self):
        result = build_rule_based_composition([], total_questions=10)
        assert result.total_questions == 10
        assert result.quiz_composition == []
        assert "default" in result.reasoning.lower()

    def test_single_topic_gets_all_questions(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "medium",
                "contextual_understanding": {"direction": "maintain"},
            }
        ]
        result = build_rule_based_composition(contexts, total_questions=10)
        assert result.total_questions == 10
        assert len(result.quiz_composition) == 1
        assert result.quiz_composition[0].count == 10
        assert result.quiz_composition[0].level.value == "medium"

    def test_harder_direction_increases_level(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "easy",
                "contextual_understanding": {"direction": "harder"},
            }
        ]
        result = build_rule_based_composition(contexts, total_questions=5)
        assert result.quiz_composition[0].level.value == "medium"

    def test_easier_direction_decreases_level(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "medium",
                "contextual_understanding": {"direction": "easier"},
            }
        ]
        result = build_rule_based_composition(contexts, total_questions=5)
        assert result.quiz_composition[0].level.value == "easy"

    def test_harder_from_hard_stays_hard(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "hard",
                "contextual_understanding": {"direction": "harder"},
            }
        ]
        result = build_rule_based_composition(contexts, total_questions=5)
        assert result.quiz_composition[0].level.value == "hard"

    def test_easier_from_easy_stays_easy(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "easy",
                "contextual_understanding": {"direction": "easier"},
            }
        ]
        result = build_rule_based_composition(contexts, total_questions=5)
        assert result.quiz_composition[0].level.value == "easy"

    def test_multiple_topics_distributes_evenly(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "easy",
                "contextual_understanding": {"direction": "maintain"},
            },
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "medium",
                "contextual_understanding": {"direction": "maintain"},
            },
        ]
        result = build_rule_based_composition(contexts, total_questions=10)
        assert len(result.quiz_composition) == 2
        total = sum(slot.count for slot in result.quiz_composition)
        assert total == 10

    def test_total_questions_respected(self):
        contexts = [
            {
                "topic_id": str(uuid.uuid4()),
                "current_level": "medium",
                "contextual_understanding": {"direction": "maintain"},
            }
            for _ in range(5)
        ]
        result = build_rule_based_composition(contexts, total_questions=8)
        total = sum(slot.count for slot in result.quiz_composition)
        assert total == 8
