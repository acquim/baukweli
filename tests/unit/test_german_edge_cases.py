"""German compound word edge case tests.

These tests verify the NLP normalizer handles German-specific challenges:
1. Compound words (Schimmelbildung, Thermostatventil)
2. Root cause vs symptom location
3. Multiple keyword prioritization
4. Category priority resolution
"""

import pytest

from src.services.nlp.normalizer import normalize_category
from src.services.nlp.taxonomy import MaintenanceCategory


class TestGermanCompoundWords:
    """Test handling of German compound words."""

    def test_case_1_schimmelbildung_compound(self):
        """
        Test Case 1: Compound word 'Schimmelbildung'

        Input: "Starke Schimmelbildung hinter dem Kleiderschrank..."
        Expected: LEGAL_MOLD
        Challenge: 'Schimmelbildung' is a compound of 'Schimmel' (mold) + 'Bildung' (formation)
        """
        text = "Starke Schimmelbildung hinter dem Kleiderschrank, Mieter droht mit Mietminderung"
        result = normalize_category(text)
        assert result == MaintenanceCategory.LEGAL_MOLD, (
            f"Expected LEGAL_MOLD for compound word 'Schimmelbildung', got {result}"
        )

    def test_case_2_technical_heating_compounds(self):
        """
        Test Case 2: Technical compound words

        Input: "Der Heizkörper im Bad wird nicht warm, Thermostatventil..."
        Expected: MEP_HEATING
        Challenge: Multiple technical compounds 'Heizkörper', 'Thermostatventil'
        """
        text = "Der Heizkörper im Bad wird nicht warm, Thermostatventil scheint defekt zu sein"
        result = normalize_category(text)
        assert result == MaintenanceCategory.MEP_HEATING, (
            f"Expected MEP_HEATING for technical compounds, got {result}"
        )

    def test_case_3_root_cause_over_symptom_location(self):
        """
        Test Case 3: Root cause prioritization

        Input: "Wasserschaden an der Fassade durch defekte Dachrinne"
        Expected: STRUCTURAL_ROOF
        Challenge: Root cause (Dachrinne/gutter) should win over symptom location (Fassade)

        Note: We avoid "Feuchtigkeitsschaden" as it triggers LEGAL_MOLD which
        has deliberately higher priority due to legal implications.
        """
        text = "Wassereintritt an der Fassade durch defekte Dachrinne verursacht"
        result = normalize_category(text)
        assert result == MaintenanceCategory.STRUCTURAL_ROOF, (
            f"Expected STRUCTURAL_ROOF (root cause) over STRUCTURAL_FACADE (symptom), got {result}"
        )

    def test_case_4_multiple_electrical_keywords(self):
        """
        Test Case 4: Multiple keywords same category

        Input: "Flackerndes Licht im Treppenhaus und lose Steckdose..."
        Expected: MEP_ELECTRIC
        Challenge: Multiple electrical indicators should reinforce classification
        """
        text = "Flackerndes Licht im Treppenhaus und lose Steckdose im Flur"
        result = normalize_category(text)
        assert result == MaintenanceCategory.MEP_ELECTRIC, (
            f"Expected MEP_ELECTRIC for multiple electrical keywords, got {result}"
        )

    def test_case_5_plumbing_over_elevator_priority(self):
        """
        Test Case 5: Category priority resolution

        Input: "Abwasserrückstau in Grundleitung, Wasser im Aufzugsschacht"
        Expected: MEP_PLUMBING
        Challenge: Plumbing (infrastructure damage) takes priority over elevator
        """
        text = "Abwasserrückstau in Grundleitung, Wasser steht im Aufzugsschacht"
        result = normalize_category(text)
        assert result == MaintenanceCategory.MEP_PLUMBING, (
            f"Expected MEP_PLUMBING (higher priority) over MEP_ELEVATOR, got {result}"
        )


class TestAdditionalGermanCases:
    """Additional German language edge cases."""

    def test_umlauts_handling(self):
        """Test proper handling of German umlauts (ä, ö, ü, ß)."""
        texts_and_expected = [
            ("Wärmedämmung defekt", MaintenanceCategory.STRUCTURAL_FACADE),
            ("Stö̈rung am Aufzug", MaintenanceCategory.MEP_ELEVATOR),  # with umlaut
            ("Nässe an der Außenwand", MaintenanceCategory.STRUCTURAL_FACADE),
        ]
        for text, expected in texts_and_expected:
            result = normalize_category(text)
            assert result == expected, f"Umlaut handling failed for: {text}"

    def test_case_insensitivity(self):
        """Test that classification is case-insensitive."""
        variants = [
            "SCHIMMEL an der Wand",
            "schimmel an der wand",
            "Schimmel An Der Wand",
        ]
        for text in variants:
            result = normalize_category(text)
            assert result == MaintenanceCategory.LEGAL_MOLD, f"Case sensitivity issue: {text}"

    def test_compound_word_substring_matching(self):
        """Test substring matching for compound words."""
        # These all contain 'schimmel' as substring
        compounds = [
            "Schimmelbefall",
            "Schimmelflecken",
            "Schimmelpilz",
            "Schimmelgeruch",
        ]
        for word in compounds:
            text = f"{word} im Keller entdeckt"
            result = normalize_category(text)
            assert result == MaintenanceCategory.LEGAL_MOLD, f"Compound matching failed for: {word}"

    def test_legal_mold_priority_over_moisture(self):
        """Mold with legal implications takes priority."""
        # Contains both moisture and mold indicators
        text = "Feuchtigkeit führte zu Schimmelbildung, Mieter will Miete kürzen"
        result = normalize_category(text)
        assert result == MaintenanceCategory.LEGAL_MOLD

    def test_fire_safety_over_electrical(self):
        """Fire safety takes priority over general electrical."""
        text = "Kabelbrand Geruch aus der Steckdose, Brandgefahr"
        result = normalize_category(text)
        assert result == MaintenanceCategory.SAFETY_FIRE

    def test_long_german_compounds(self):
        """Test very long German compound words."""
        compounds = [
            ("Warmwasserversorgungsausfall", MaintenanceCategory.MEP_HEATING),
            ("Elektroinstallationsproblem", MaintenanceCategory.MEP_ELECTRIC),
        ]
        for word, expected in compounds:
            text = f"{word} in Wohnung 3"
            result = normalize_category(text)
            assert result == expected, f"Long compound failed for: {word}"
