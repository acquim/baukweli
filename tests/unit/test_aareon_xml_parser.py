"""Tests for Aareon XML parser."""

import pytest

from src.services.xml_handler.aareon_parser import parse_aareon_xml


class TestAareonXMLParser:
    """Tests for Aareon Wodis XML parsing."""

    def test_valid_xml(self):
        """Parse valid Aareon XML with Meldung elements."""
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <Meldungen>
            <Meldung>
                <Meldungsnummer>M-001</Meldungsnummer>
                <Wirtschaftseinheit>WE100</Wirtschaftseinheit>
                <Verwaltungseinheit>VE01</Verwaltungseinheit>
                <Meldungstext>Wasserschaden im Bad</Meldungstext>
                <Gewerk>Sanitaer</Gewerk>
                <Eingangsdatum>2024-01-15</Eingangsdatum>
                <Status>Offen</Status>
                <Adresse>Teststr. 1</Adresse>
                <Mieter>Max Mustermann</Mieter>
            </Meldung>
            <Meldung>
                <Meldungsnummer>M-002</Meldungsnummer>
                <Wirtschaftseinheit>WE200</Wirtschaftseinheit>
                <Meldungstext>Heizung defekt</Meldungstext>
                <Gewerk>Heizung</Gewerk>
                <Eingangsdatum>2024-01-16</Eingangsdatum>
                <Status>Neu</Status>
            </Meldung>
        </Meldungen>"""

        result = parse_aareon_xml(xml)

        assert result.erp_system == "aareon_wodis"
        assert result.total == 2
        assert result.valid == 2
        assert len(result.rows) == 2
        assert len(result.errors) == 0

        row1 = result.rows[0]
        assert row1["ticket_id"] == "M-001"
        assert row1["building_id"] == "WE100"
        assert row1["unit_id"] == "VE01"
        assert row1["description"] == "Wasserschaden im Bad"
        assert row1["category"] == "Sanitaer"

    def test_namespaced_xml(self):
        """Parse XML with namespace prefixes."""
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <aw:Meldungen xmlns:aw="http://aareon.com/wodis">
            <aw:Meldung>
                <aw:Meldungsnummer>M-010</aw:Meldungsnummer>
                <aw:Wirtschaftseinheit>WE500</aw:Wirtschaftseinheit>
                <aw:Meldungstext>Fensterdichtung defekt</aw:Meldungstext>
                <aw:Gewerk>Fenster</aw:Gewerk>
            </aw:Meldung>
        </aw:Meldungen>"""

        result = parse_aareon_xml(xml)

        assert result.valid == 1
        assert result.rows[0]["building_id"] == "WE500"
        assert result.rows[0]["description"] == "Fensterdichtung defekt"

    def test_empty_xml(self):
        """Empty Meldungen element returns no rows."""
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <Meldungen></Meldungen>"""

        result = parse_aareon_xml(xml)

        assert result.total == 0
        assert result.valid == 0
        assert len(result.rows) == 0

    def test_malformed_xml(self):
        """Malformed XML returns parse error."""
        xml = b"<not valid xml><unclosed"

        result = parse_aareon_xml(xml)

        assert result.total == 0
        assert result.valid == 0
        assert len(result.errors) == 1
        assert "XML parse error" in result.errors[0]

    def test_missing_required_fields(self):
        """Records missing description or building_id are rejected."""
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <Meldungen>
            <Meldung>
                <Meldungsnummer>M-099</Meldungsnummer>
                <Status>Offen</Status>
            </Meldung>
        </Meldungen>"""

        result = parse_aareon_xml(xml)

        assert result.total == 1
        assert result.valid == 0
        assert len(result.errors) == 1
        assert "Missing required fields" in result.errors[0]

    def test_mixed_valid_and_invalid(self):
        """Mix of valid and invalid records is handled correctly."""
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <Meldungen>
            <Meldung>
                <Wirtschaftseinheit>WE100</Wirtschaftseinheit>
                <Meldungstext>Valid record</Meldungstext>
            </Meldung>
            <Meldung>
                <Meldungsnummer>M-BAD</Meldungsnummer>
            </Meldung>
        </Meldungen>"""

        result = parse_aareon_xml(xml)

        assert result.total == 2
        assert result.valid == 1
        assert len(result.errors) == 1
