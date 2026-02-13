"""Tests for briefing API priority calculation."""

import pytest

from src.api.v1.endpoints.briefing import calculate_priority_score


class TestPriorityCalculation:
    """Tests for priority score calculation."""

    def test_legal_mold_high_priority(self):
        """Test LEGAL_MOLD category gets high severity."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "LEGAL_MOLD", False, False
        )
        assert severity == 100.0
        assert recurrence == 0.0
        assert human_flag == 0.0
        # Total = 100 * 0.5 = 50
        assert total == 50.0

    def test_ghost_adds_recurrence(self):
        """Test ghost flag adds recurrence score."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "UNKNOWN", True, False
        )
        assert recurrence == 100.0
        # Total = 0 * 0.5 + 100 * 0.3 = 30
        assert total == 30.0

    def test_human_flag_adds_score(self):
        """Test human flag adds to score."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "UNKNOWN", False, True
        )
        assert human_flag == 100.0
        # Total = 0 * 0.5 + 0 * 0.3 + 100 * 0.2 = 20
        assert total == 20.0

    def test_all_factors_combined(self):
        """Test all factors combined."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "LEGAL_MOLD", True, True
        )
        # Total = 100 * 0.5 + 100 * 0.3 + 100 * 0.2 = 100
        assert total == 100.0

    def test_unknown_category_zero_severity(self):
        """Test unknown category has zero severity."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "UNKNOWN", False, False
        )
        assert severity == 0.0
        assert total == 0.0

    def test_invalid_category_zero_severity(self):
        """Test invalid category string has zero severity."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "INVALID_CAT", False, False
        )
        assert severity == 0.0
        assert total == 0.0

    def test_safety_fire_high_severity(self):
        """Test SAFETY_FIRE gets high severity."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "SAFETY_FIRE", False, False
        )
        assert severity == 90.0
        # Total = 90 * 0.5 = 45
        assert total == 45.0

    def test_plumbing_medium_severity(self):
        """Test MEP_PLUMBING gets medium severity."""
        total, severity, recurrence, human_flag = calculate_priority_score(
            "MEP_PLUMBING", False, False
        )
        assert severity == 70.0
        # Total = 70 * 0.5 = 35
        assert total == 35.0
