"""Unit tests for the scoring service — difficulty direction + trend computation."""

import pytest

from app.services.scoring_service import ScoringService


class TestComputeNextDifficultyDirection:
    def test_high_accuracy_improving_goes_harder(self):
        assert ScoringService.compute_next_difficulty_direction(0.85, "improving") == "harder"

    def test_high_accuracy_stable_goes_harder(self):
        assert ScoringService.compute_next_difficulty_direction(0.82, "stable") == "harder"

    def test_high_accuracy_declining_stays(self):
        assert ScoringService.compute_next_difficulty_direction(0.80, "declining") == "maintain"

    def test_medium_accuracy_maintains(self):
        assert ScoringService.compute_next_difficulty_direction(0.65, "stable") == "maintain"

    def test_low_accuracy_improving_maintains(self):
        assert ScoringService.compute_next_difficulty_direction(0.45, "improving") == "maintain"

    def test_low_accuracy_declining_goes_easier(self):
        assert ScoringService.compute_next_difficulty_direction(0.30, "declining") == "easier"

    def test_very_low_accuracy_goes_easier(self):
        assert ScoringService.compute_next_difficulty_direction(0.20, "stable") == "easier"

    def test_zero_accuracy(self):
        assert ScoringService.compute_next_difficulty_direction(0.0, "declining") == "easier"

    def test_perfect_accuracy(self):
        assert ScoringService.compute_next_difficulty_direction(1.0, "improving") == "harder"

    def test_boundary_60_percent(self):
        assert ScoringService.compute_next_difficulty_direction(0.60, "stable") == "maintain"

    def test_boundary_80_percent_declining(self):
        assert ScoringService.compute_next_difficulty_direction(0.80, "declining") == "maintain"


class TestComputeTrend:
    def test_single_score_is_stable(self):
        assert ScoringService.compute_trend([70.0]) == "stable"

    def test_empty_is_stable(self):
        assert ScoringService.compute_trend([]) == "stable"

    def test_improving_trend(self):
        assert ScoringService.compute_trend([50.0, 55.0, 62.0, 70.0]) == "improving"

    def test_declining_trend(self):
        assert ScoringService.compute_trend([80.0, 75.0, 68.0, 60.0]) == "declining"

    def test_stable_trend(self):
        assert ScoringService.compute_trend([65.0, 66.0, 65.0, 66.0]) == "stable"

    def test_two_scores_improving(self):
        assert ScoringService.compute_trend([50.0, 60.0]) == "improving"

    def test_slight_fluctuation_is_stable(self):
        assert ScoringService.compute_trend([60.0, 62.0, 61.0, 63.0]) == "stable"
