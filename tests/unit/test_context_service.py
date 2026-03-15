"""Unit tests for context service helpers."""

import pytest

from app.services.context_service import ContextService


class TestResolveLevel:
    def test_harder_from_easy(self):
        assert ContextService._resolve_level("easy", "harder") == "medium"

    def test_harder_from_medium(self):
        assert ContextService._resolve_level("medium", "harder") == "hard"

    def test_harder_from_hard_stays(self):
        assert ContextService._resolve_level("hard", "harder") == "hard"

    def test_easier_from_hard(self):
        assert ContextService._resolve_level("hard", "easier") == "medium"

    def test_easier_from_medium(self):
        assert ContextService._resolve_level("medium", "easier") == "easy"

    def test_easier_from_easy_stays(self):
        assert ContextService._resolve_level("easy", "easier") == "easy"

    def test_maintain_stays_same(self):
        for level in ("easy", "medium", "hard"):
            assert ContextService._resolve_level(level, "maintain") == level
