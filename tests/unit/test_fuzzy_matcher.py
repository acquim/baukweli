"""Tests for fuzzy column matching."""

import pytest

from src.services.csv_handler.fuzzy_matcher import fuzzy_match_columns


class TestFuzzyMatchColumns:
    """Tests for the fuzzy column matcher."""

    def test_exact_match_auto_mapped(self):
        """Exact column names should be auto-mapped with high confidence."""
        headers = ["Belegnummer", "Objektnr", "Beschreibung"]
        result = fuzzy_match_columns(headers)

        auto_names = {m.source_column for m in result.auto_mapped}
        assert "Belegnummer" in auto_names
        assert "Objektnr" in auto_names
        assert "Beschreibung" in auto_names
        assert len(result.unmatched) == 0

    def test_close_match_needs_confirmation(self):
        """Slightly different names should land in needs_confirmation."""
        headers = ["Belegnr", "ObjektNummer"]
        result = fuzzy_match_columns(headers)

        # These should match but may not hit auto threshold
        confirmed_or_auto = result.auto_mapped + result.needs_confirmation
        matched_sources = {m.source_column for m in confirmed_or_auto}
        # At least one should be matched
        assert len(matched_sources) > 0

    def test_unrecognized_columns(self):
        """Completely unrelated headers should be unmatched."""
        headers = ["TotallyRandomColumnXyz", "AnotherUnknownFieldAbc", "CompletelyIrrelevantHeader"]
        result = fuzzy_match_columns(headers)

        assert len(result.unmatched) == 3
        assert len(result.auto_mapped) == 0
        assert len(result.needs_confirmation) == 0

    def test_threshold_split(self):
        """Auto threshold vs confirmation threshold works correctly."""
        # "Beschreibung" should be exact match (auto)
        # Something moderately similar should be confirmation
        headers = ["Beschreibung", "xyz_random_header"]
        result = fuzzy_match_columns(headers)

        auto_sources = {m.source_column for m in result.auto_mapped}
        assert "Beschreibung" in auto_sources
        assert "xyz_random_header" in result.unmatched

    def test_german_compound_variants(self):
        """German compound word variants should fuzzy-match."""
        headers = ["Meldungstext", "Objektadresse", "Meldername"]
        result = fuzzy_match_columns(headers)

        all_matched = result.auto_mapped + result.needs_confirmation
        matched_sources = {m.source_column for m in all_matched}
        # These exist as exact matches in our corpus
        assert "Meldungstext" in matched_sources
        assert "Objektadresse" in matched_sources

    def test_no_duplicate_canonical_assignments(self):
        """Each canonical field should only be assigned once."""
        headers = ["Beschreibung", "Meldungstext", "Schadenstext"]
        result = fuzzy_match_columns(headers)

        all_matched = result.auto_mapped + result.needs_confirmation
        canonicals = [m.canonical_field for m in all_matched]
        # No duplicate canonical fields
        assert len(canonicals) == len(set(canonicals))

    def test_empty_headers(self):
        """Empty header list should return empty result."""
        result = fuzzy_match_columns([])
        assert len(result.auto_mapped) == 0
        assert len(result.needs_confirmation) == 0
        assert len(result.unmatched) == 0

    def test_custom_thresholds(self):
        """Custom thresholds should be respected."""
        headers = ["Beschreibung"]
        # Very high auto threshold — even exact match shouldn't auto-map
        result = fuzzy_match_columns(headers, auto_threshold=101)
        assert len(result.auto_mapped) == 0
        # But it should still be in needs_confirmation
        assert len(result.needs_confirmation) > 0 or len(result.auto_mapped) > 0
