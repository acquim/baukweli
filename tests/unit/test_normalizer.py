"""Tests for the category normalizer."""

import pytest

from src.services.nlp.normalizer import get_category_confidence, normalize_category
from src.services.nlp.taxonomy import MaintenanceCategory


class TestNormalizeCategory:
    """Tests for normalize_category function."""

    def test_empty_text_returns_unknown(self):
        """Empty text should return UNKNOWN category."""
        assert normalize_category("") == MaintenanceCategory.UNKNOWN
        assert normalize_category(None) == MaintenanceCategory.UNKNOWN

    def test_mold_category_detection(self):
        """Test detection of mold-related issues."""
        texts = [
            "Schimmel in der Ecke",
            "Schimmelbildung im Badezimmer",
            "Schimmelpilzbefall an der Wand",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.LEGAL_MOLD, f"Failed for: {text}"

    def test_plumbing_category_detection(self):
        """Test detection of plumbing issues."""
        texts = [
            "Abwasserrückstau im Keller",
            "Verstopfung im Abfluss",
            "Rohrbruch in der Wand",
            "Toilette läuft ständig",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.MEP_PLUMBING, f"Failed for: {text}"

    def test_heating_category_detection(self):
        """Test detection of heating issues."""
        texts = [
            "Heizung funktioniert nicht",
            "Heizkörper wird nicht warm",
            "Thermostat defekt",
            "Warmwasser fehlt",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.MEP_HEATING, f"Failed for: {text}"

    def test_electrical_category_detection(self):
        """Test detection of electrical issues."""
        texts = [
            "Steckdose funktioniert nicht",
            "Licht flackert",
            "Stromausfall in der Wohnung",
            "Sicherung fliegt ständig raus",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.MEP_ELECTRIC, f"Failed for: {text}"

    def test_elevator_category_detection(self):
        """Test detection of elevator issues."""
        texts = [
            "Aufzug funktioniert nicht",
            "Fahrstuhl steckt fest",
            "Aufzugstür schließt nicht richtig",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.MEP_ELEVATOR, f"Failed for: {text}"

    def test_roof_category_detection(self):
        """Test detection of roof issues."""
        texts = [
            "Dach undicht",
            "Dachziegel lose",
            "Dachrinne verstopft",
            "Es regnet durch das Dach",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.STRUCTURAL_ROOF, f"Failed for: {text}"

    def test_facade_category_detection(self):
        """Test detection of facade issues."""
        texts = [
            "Fassade hat Risse",
            "Putz bröckelt ab",
            "Außenwand feucht",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.STRUCTURAL_FACADE, f"Failed for: {text}"

    def test_fire_safety_category_detection(self):
        """Test detection of fire safety issues."""
        texts = [
            "Rauchmelder piept ständig",
            "Brandschutztür klemmt",
            "Feuerlöscher fehlt",
            "Fluchtweg blockiert",
        ]
        for text in texts:
            result = normalize_category(text)
            assert result == MaintenanceCategory.SAFETY_FIRE, f"Failed for: {text}"

    def test_raw_category_is_considered(self):
        """Test that raw category from ERP is considered in classification."""
        # Ambiguous text but clear raw category
        result = normalize_category(
            "Problem im Bad",
            raw_category="Heizung",
        )
        assert result == MaintenanceCategory.MEP_HEATING

    def test_priority_resolution_mold_over_plumbing(self):
        """Mold takes priority over plumbing when both present."""
        text = "Wasserschaden mit Schimmelbildung"
        result = normalize_category(text)
        assert result == MaintenanceCategory.LEGAL_MOLD

    def test_echeck_detected_as_electric(self):
        """E-Check (electrical safety inspection) should map to MEP_ELECTRIC."""
        assert normalize_category("E-Check") == MaintenanceCategory.MEP_ELECTRIC
        assert normalize_category("E-Check Leerwohnung", "ELE") == MaintenanceCategory.MEP_ELECTRIC
        assert normalize_category("E-Check", "ELEK") == MaintenanceCategory.MEP_ELECTRIC

    def test_bautrocknung_detected_as_mold(self):
        """Construction drying is a mold/water damage follow-up."""
        assert normalize_category("Bautrocknung (Folge)") == MaintenanceCategory.LEGAL_MOLD
        assert normalize_category("Bautrockner Miete") == MaintenanceCategory.LEGAL_MOLD
        assert normalize_category("Trocknungsgerät (Miete)") == MaintenanceCategory.LEGAL_MOLD

    def test_herdanschluss_detected_as_electric(self):
        """Stove connection is electrical work."""
        assert normalize_category("Herdanschluss") == MaintenanceCategory.MEP_ELECTRIC

    def test_sturmschaden_detected_as_roof(self):
        """Storm damage with tiles is a roof issue."""
        assert normalize_category("Sturmschaden Ziegel") == MaintenanceCategory.STRUCTURAL_ROOF

    def test_anstrich_detected_as_facade(self):
        """Paint repair maps to structural facade."""
        assert normalize_category("Anstrich Ausbesserung", "MAL") == MaintenanceCategory.STRUCTURAL_FACADE

    def test_english_casavi_tickets(self):
        """English-language tickets from Casavi should be classified."""
        assert normalize_category("Moisture in Bathroom", "Water Damage") == MaintenanceCategory.LEGAL_MOLD
        assert normalize_category("Outlet Sparking", "Electrical") == MaintenanceCategory.MEP_ELECTRIC
        assert normalize_category("Radiator cold", "Heating") == MaintenanceCategory.MEP_HEATING
        assert normalize_category("Touch-up (Follow-up)", "Painting") == MaintenanceCategory.STRUCTURAL_FACADE


class TestCategoryConfidence:
    """Tests for get_category_confidence function."""

    def test_high_confidence_single_category(self):
        """Clear single category should have high confidence."""
        category, confidence = get_category_confidence("Schimmelbildung überall")
        assert category == MaintenanceCategory.LEGAL_MOLD
        assert confidence > 0.7

    def test_low_confidence_multiple_categories(self):
        """Mixed signals should have lower confidence."""
        # This text has signals for multiple categories
        category, confidence = get_category_confidence(
            "Heizung kaputt und Steckdose lose und Dach undicht"
        )
        # Confidence should be lower due to multiple matches
        assert confidence < 0.8

    def test_zero_confidence_unknown(self):
        """Unknown category should have zero confidence."""
        category, confidence = get_category_confidence("Hallo Welt")
        assert category == MaintenanceCategory.UNKNOWN
        assert confidence == 0.0
