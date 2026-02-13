"""Tests for buildings API endpoints."""

import uuid
from datetime import datetime

import pytest

from src.api.v1.endpoints.buildings import get_risk_level, parse_unit_position


class TestParseUnitPosition:
    """Tests for unit position parsing."""

    def test_numeric_format_101(self):
        """Test parsing 101 as floor 1, position 1."""
        floor, pos = parse_unit_position("101", 5, 4)
        assert floor == 1
        assert pos == 1

    def test_numeric_format_305(self):
        """Test parsing 305 as floor 3, position 5."""
        floor, pos = parse_unit_position("305", 5, 4)
        assert floor == 3
        assert pos == 5

    def test_ground_floor_eg(self):
        """Test parsing EG-02 as floor 0, position 2."""
        floor, pos = parse_unit_position("EG-02", 5, 4)
        assert floor == 0
        assert pos == 2

    def test_basement_b1(self):
        """Test parsing B1-01 as floor -1, position 1."""
        floor, pos = parse_unit_position("B1-01", 5, 4)
        assert floor == -1
        assert pos == 1

    def test_dot_notation(self):
        """Test parsing 2.3 as floor 2, position 3."""
        floor, pos = parse_unit_position("2.3", 5, 4)
        assert floor == 2
        assert pos == 3

    def test_empty_string(self):
        """Test empty string returns 0, 0."""
        floor, pos = parse_unit_position("", 5, 4)
        assert floor == 0
        assert pos == 0

    def test_none_value(self):
        """Test None value returns 0, 0."""
        floor, pos = parse_unit_position(None, 5, 4)
        assert floor == 0
        assert pos == 0


class TestGetRiskLevel:
    """Tests for risk level calculation."""

    def test_critical_high_priority(self):
        """Test critical level for high priority."""
        level = get_risk_level(100, 1, False)
        assert level == "critical"

    def test_critical_ghost_multiple(self):
        """Test critical level for ghost with 3+ tickets."""
        level = get_risk_level(50, 3, True)
        assert level == "critical"

    def test_high_medium_priority(self):
        """Test high level for medium-high priority."""
        level = get_risk_level(70, 1, False)
        assert level == "high"

    def test_high_ghost_with_two(self):
        """Test high level for ghost with 2 tickets."""
        level = get_risk_level(30, 2, True)
        assert level == "high"

    def test_medium_multiple_tickets(self):
        """Test medium level for 2+ tickets."""
        level = get_risk_level(20, 2, False)
        assert level == "medium"

    def test_low_single_ticket(self):
        """Test low level for single low priority ticket."""
        level = get_risk_level(10, 1, False)
        assert level == "low"
