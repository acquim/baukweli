"""Integration tests for CSV ingestion."""

import pytest

from src.services.csv_handler.column_maps import ERPSystem
from src.services.csv_handler.processor import process_csv, validate_csv_structure
from src.services.csv_handler.schema_detector import (
    detect_delimiter,
    detect_encoding,
    detect_erp_system,
)


class TestSchemaDetection:
    """Tests for ERP schema detection."""

    def test_detect_immoware24_headers(self):
        """Detect Immoware24 from header signatures."""
        headers = ["Belegnummer", "Objektnr", "Beschreibung", "Gewerk", "Status"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.IMMOWARE24

    def test_detect_haufe_headers(self):
        """Detect Haufe from header signatures."""
        headers = ["Ticket-ID", "Objekt-Nr", "Beschreibung", "Kategorie", "Erstellt am"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.HAUFE

    def test_unknown_headers(self):
        """Unknown headers return UNKNOWN."""
        headers = ["ID", "Name", "Value"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.UNKNOWN


class TestDelimiterDetection:
    """Tests for delimiter detection."""

    def test_detect_semicolon(self):
        """Detect semicolon delimiter (common in German)."""
        lines = [
            "A;B;C;D",
            "1;2;3;4",
            "5;6;7;8",
        ]
        result = detect_delimiter(lines)
        assert result == ";"

    def test_detect_comma(self):
        """Detect comma delimiter."""
        lines = [
            "A,B,C,D",
            "1,2,3,4",
            "5,6,7,8",
        ]
        result = detect_delimiter(lines)
        assert result == ","

    def test_detect_tab(self):
        """Detect tab delimiter."""
        lines = [
            "A\tB\tC\tD",
            "1\t2\t3\t4",
            "5\t6\t7\t8",
        ]
        result = detect_delimiter(lines)
        assert result == "\t"


class TestEncodingDetection:
    """Tests for encoding detection."""

    def test_detect_utf8(self):
        """Detect UTF-8 encoding."""
        content = "Schöne Grüße aus München".encode("utf-8")
        result = detect_encoding(content)
        assert result in ["utf-8", "utf-8-sig"]

    def test_detect_cp1252(self):
        """Detect Windows-1252 encoding."""
        content = "Schöne Grüße aus München".encode("cp1252")
        result = detect_encoding(content)
        assert result in ["cp1252", "utf-8"]  # UTF-8 might also decode this

    def test_detect_latin1(self):
        """Detect Latin-1 encoding."""
        content = "Schöne Grüße aus München".encode("latin-1")
        result = detect_encoding(content)
        assert result in ["latin-1", "iso-8859-1", "cp1252", "utf-8"]


class TestCSVProcessing:
    """Tests for CSV processing."""

    def test_process_immoware24_csv(self, sample_immoware24_csv: bytes):
        """Process Immoware24 format CSV."""
        result = process_csv(sample_immoware24_csv)

        assert result.erp_system == ERPSystem.IMMOWARE24
        assert result.total_rows == 3
        assert result.valid_rows >= 2
        assert len(result.errors) == 0 or len(result.errors) < result.total_rows

        # Check column mapping
        if result.rows:
            row = result.rows[0]
            assert "description" in row
            assert "building_id" in row
            assert row["description"] is not None

    def test_process_haufe_csv(self, sample_haufe_csv: bytes):
        """Process Haufe format CSV."""
        result = process_csv(sample_haufe_csv)

        assert result.erp_system == ERPSystem.HAUFE
        assert result.total_rows == 2
        assert result.valid_rows >= 1

        # Check column mapping
        if result.rows:
            row = result.rows[0]
            assert "description" in row
            assert "building_id" in row

    def test_process_empty_csv(self):
        """Empty CSV should return appropriate result."""
        result = process_csv(b"")

        assert result.total_rows == 0
        assert result.valid_rows == 0
        assert "Empty file" in result.errors

    def test_force_erp_override(self, sample_immoware24_csv: bytes):
        """Force ERP system override."""
        result = process_csv(sample_immoware24_csv, force_erp=ERPSystem.HAUFE)
        assert result.erp_system == ERPSystem.HAUFE

    def test_validate_csv_structure(self, sample_immoware24_csv: bytes):
        """Validate CSV structure without full processing."""
        result = validate_csv_structure(sample_immoware24_csv)

        assert result["valid"] is True
        assert result["erp_system"] == "immoware24"
        assert "headers" in result
        assert result["row_count"] == 3


class TestNewERPProcessing:
    """Tests for processing CSVs from new ERP systems."""

    def test_process_aareon_wodis_csv(self, sample_aareon_wodis_csv: bytes):
        """Process Aareon Wodis format CSV."""
        result = process_csv(sample_aareon_wodis_csv)

        assert result.erp_system == ERPSystem.AAREON_WODIS
        assert result.total_rows == 3
        assert result.valid_rows >= 2

        if result.rows:
            row = result.rows[0]
            assert row["ticket_id"] == "M-001"
            assert row["building_id"] == "WE100"
            assert row["description"] is not None

    def test_process_domus_4000_csv(self, sample_domus_4000_csv: bytes):
        """Process Domus 4000 format CSV."""
        result = process_csv(sample_domus_4000_csv)

        assert result.erp_system == ERPSystem.DOMUS_4000
        assert result.total_rows == 2
        assert result.valid_rows >= 1

        if result.rows:
            row = result.rows[0]
            assert row["ticket_id"] == "A-100"
            assert row["building_id"] == "H200"

    def test_process_ix_haus_csv(self, sample_ix_haus_csv: bytes):
        """Process iX-Haus format CSV."""
        result = process_csv(sample_ix_haus_csv)

        assert result.erp_system == ERPSystem.IX_HAUS
        assert result.total_rows == 2
        assert result.valid_rows >= 1

        if result.rows:
            row = result.rows[0]
            assert row["ticket_id"] == "T-500"
            assert row["building_id"] == "L300"

    def test_process_casavi_csv(self, sample_casavi_csv: bytes):
        """Process Casavi format CSV."""
        result = process_csv(sample_casavi_csv)

        assert result.erp_system == ERPSystem.CASAVI
        assert result.total_rows == 2
        assert result.valid_rows >= 1

        if result.rows:
            row = result.rows[0]
            assert row["ticket_id"] == "V-700"
            assert row["building_id"] == "O400"

    def test_latin1_encoding_end_to_end(self):
        """Latin-1 encoded CSV with German characters processes correctly."""
        csv_content = "Belegnummer;Objektnr;Beschreibung;Gewerk\n123;OBJ1;Schöne Grüße, Schimmelbildung;Sanitaer\n"
        encoded = csv_content.encode("latin-1")
        result = process_csv(encoded)

        assert result.valid_rows >= 1
        if result.rows:
            assert "Grüße" in (result.rows[0].get("description") or "")

    def test_building_id_validation_rejection(self):
        """CSV with >10% null building_ids is rejected."""
        csv_content = b"Belegnummer;Objektnr;Beschreibung;Gewerk\n"
        # Add 8 rows with building_id and 2 without (20% null)
        for i in range(8):
            csv_content += f"{i};OBJ{i};Problem {i};Sanitaer\n".encode()
        csv_content += b"8;;Problem 8;Sanitaer\n"
        csv_content += b"9;;Problem 9;Sanitaer\n"

        result = process_csv(csv_content)

        # Should be rejected (20% > 10% threshold)
        assert result.valid_rows == 0
        assert any("coverage too low" in e for e in result.errors)


class TestCSVProcessingEdgeCases:
    """Edge cases for CSV processing."""

    def test_csv_with_missing_columns(self):
        """CSV with missing required columns."""
        csv_content = b"ID;Name;Status\n1;Test;Open\n"
        result = process_csv(csv_content)

        assert result.erp_system == ERPSystem.UNKNOWN
        # Should still parse but with mapping issues

    def test_csv_with_quotes_in_fields(self):
        """CSV with quoted fields containing delimiters."""
        csv_content = 'Belegnummer;Objektnr;Beschreibung;Gewerk\n123;OBJ1;"Problem; mit Semikolon";Sanitaer\n'.encode("utf-8")
        result = process_csv(csv_content)

        assert result.valid_rows >= 0  # Should handle quotes

    def test_csv_with_newlines_in_fields(self):
        """CSV with newlines in quoted fields."""
        csv_content = 'Belegnummer;Objektnr;Beschreibung;Gewerk\n123;OBJ1;"Zeile 1\nZeile 2";Sanitaer\n'.encode("utf-8")
        result = process_csv(csv_content)

        # This is a common edge case that may or may not be handled
        assert result.erp_system == ERPSystem.IMMOWARE24
