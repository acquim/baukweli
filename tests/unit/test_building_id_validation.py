"""Tests for building ID validation gate."""

import pytest

from src.services.csv_handler.processor import validate_building_id_coverage


class TestBuildingIdValidation:
    """Tests for validate_building_id_coverage."""

    def test_valid_data(self):
        """All rows have building_id — passes validation."""
        rows = [
            {"building_id": "B001", "description": "Test"},
            {"building_id": "B002", "description": "Test 2"},
            {"building_id": "B003", "description": "Test 3"},
        ]
        is_valid, error = validate_building_id_coverage(rows)
        assert is_valid is True
        assert error is None

    def test_all_null_rejected(self):
        """All building_ids null/empty — rejected."""
        rows = [
            {"building_id": None, "description": "Test"},
            {"building_id": "", "description": "Test 2"},
            {"building_id": None, "description": "Test 3"},
        ]
        is_valid, error = validate_building_id_coverage(rows)
        assert is_valid is False
        assert "entirely empty" in error

    def test_threshold_boundary_passes(self):
        """Exactly 10% null — should pass (not >10%)."""
        rows = [{"building_id": f"B{i}", "description": "T"} for i in range(9)]
        rows.append({"building_id": None, "description": "T"})  # 1/10 = 10%

        is_valid, error = validate_building_id_coverage(rows, threshold=0.10)
        assert is_valid is True
        assert error is None

    def test_threshold_boundary_fails(self):
        """11% null — should fail (>10%)."""
        rows = [{"building_id": f"B{i}", "description": "T"} for i in range(8)]
        rows.append({"building_id": None, "description": "T"})
        rows.append({"building_id": "", "description": "T"})  # 2/10 = 20%

        is_valid, error = validate_building_id_coverage(rows, threshold=0.10)
        assert is_valid is False
        assert "coverage too low" in error

    def test_empty_rows_passes(self):
        """No rows — passes (nothing to validate)."""
        is_valid, error = validate_building_id_coverage([])
        assert is_valid is True
        assert error is None

    def test_single_null_in_many_passes(self):
        """1 null out of 100 — well under 10% threshold."""
        rows = [{"building_id": f"B{i}", "description": "T"} for i in range(99)]
        rows.append({"building_id": None, "description": "T"})

        is_valid, error = validate_building_id_coverage(rows)
        assert is_valid is True
        assert error is None

    def test_custom_threshold(self):
        """Custom threshold of 50% allows more nulls."""
        rows = [
            {"building_id": "B1", "description": "T"},
            {"building_id": None, "description": "T"},
            {"building_id": "B3", "description": "T"},
            {"building_id": None, "description": "T"},
        ]
        # 2/4 = 50%, threshold 0.50 means >50% fails
        is_valid, error = validate_building_id_coverage(rows, threshold=0.50)
        assert is_valid is True
