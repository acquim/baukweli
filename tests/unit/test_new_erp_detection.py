"""Tests for new ERP system detection and column mapping."""

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.custom_column_mapping import CustomColumnMapping
from src.models.ticket import Ticket
from src.services.csv_handler.column_maps import (
    AAREON_WODIS_COLUMNS,
    CASAVI_COLUMNS,
    DOMUS_4000_COLUMNS,
    ERPSystem,
    IMMOWARE24_COLUMNS,
    IX_HAUS_COLUMNS,
    map_columns,
)
from src.services.csv_handler.processor import process_csv
from src.services.csv_handler.schema_detector import detect_erp_system


class TestAareonWodisDetection:
    """Tests for Aareon Wodis Sigma detection."""

    def test_detect_aareon_wodis_signatures(self):
        headers = ["Meldungsnr", "Wirtschaftseinheit", "Verwaltungseinheit", "Meldungstext", "Gewerk"]
        assert detect_erp_system(headers) == ERPSystem.AAREON_WODIS

    def test_detect_aareon_wodis_unique_identifier(self):
        headers = ["Wirtschaftseinheit", "Beschreibung", "Status"]
        assert detect_erp_system(headers) == ERPSystem.AAREON_WODIS

    def test_aareon_wodis_column_mapping(self):
        row = {
            "Meldungsnr": "M-001",
            "Wirtschaftseinheit": "WE123",
            "Verwaltungseinheit": "VE01",
            "Meldungstext": "Wasserschaden im Bad",
            "Gewerk": "Sanitaer",
            "Eingangsdatum": "2024-01-15",
            "Status": "Offen",
            "Adresse": "Teststr. 1",
            "Mieter": "Max Mustermann",
            "Mieternummer": "T001",
        }
        mapped = map_columns(row, ERPSystem.AAREON_WODIS)
        assert mapped["ticket_id"] == "M-001"
        assert mapped["building_id"] == "WE123"
        assert mapped["unit_id"] == "VE01"
        assert mapped["description"] == "Wasserschaden im Bad"
        assert mapped["category"] == "Sanitaer"
        assert mapped["tenant_id"] == "T001"


class TestDomus4000Detection:
    """Tests for Domus 4000 detection."""

    def test_detect_domus_4000_signatures(self):
        headers = ["Auftragsnummer", "Hausnummer", "Auftragstext", "Handwerkerleistung"]
        assert detect_erp_system(headers) == ERPSystem.DOMUS_4000

    def test_detect_domus_4000_unique_identifier(self):
        headers = ["Auftragsnummer", "Beschreibung", "Status"]
        assert detect_erp_system(headers) == ERPSystem.DOMUS_4000

    def test_domus_4000_column_mapping(self):
        row = {
            "Auftragsnummer": "A-100",
            "Hausnummer": "H200",
            "Wohnungsnr": "W01",
            "Auftragstext": "Heizung defekt",
            "Handwerkerleistung": "Heizung",
            "Auftragsdatum": "2024-02-01",
            "Auftragsstatus": "Neu",
            "Anschrift": "Musterweg 5",
            "Melder": "Anna Schmidt",
            "Mieternr": "M100",
        }
        mapped = map_columns(row, ERPSystem.DOMUS_4000)
        assert mapped["ticket_id"] == "A-100"
        assert mapped["building_id"] == "H200"
        assert mapped["unit_id"] == "W01"
        assert mapped["description"] == "Heizung defekt"
        assert mapped["category"] == "Heizung"
        assert mapped["tenant_id"] == "M100"


    def test_detect_domus_4000_standard_export(self):
        """Domus 4000 standard export with Vorgangsnummer and AdressenLFN."""
        headers = ["Vorgangsnummer", "Objekt", "Einheit", "Belegdatum", "AdressenLFN", "Name", "Gewerk", "Betrag netto", "BelegText", "Zahlungsstatus"]
        assert detect_erp_system(headers) == ERPSystem.DOMUS_4000

    def test_domus_4000_standard_column_mapping(self):
        """Standard export columns map to canonical fields including vendor_id and cost."""
        row = {
            "Vorgangsnummer": "RE-2026-001",
            "Objekt": "102",
            "Einheit": "502.01",
            "Belegdatum": "15.01.2026",
            "AdressenLFN": "50042",
            "Name": "SchimmelEx Sanierung",
            "Gewerk": "MALER",
            "Betrag netto": "1200,00",
            "BelegText": "Sanierung Schimmel",
            "Zahlungsstatus": "1",
        }
        mapped = map_columns(row, ERPSystem.DOMUS_4000)
        assert mapped["ticket_id"] == "RE-2026-001"
        assert mapped["building_id"] == "102"
        assert mapped["unit_id"] == "502.01"
        assert mapped["created_at"] == "15.01.2026"
        assert mapped["category"] == "MALER"
        assert mapped["description"] == "Sanierung Schimmel"
        assert mapped["vendor_id"] == "50042"
        assert mapped["cost"] == "1200,00"
        assert mapped["status"] == "1"

    def test_detect_domus_4000_billing_module(self):
        """Domus 4000 billing-module export (Belegverwaltung) uses different column names."""
        headers = ["ObjektNr", "EinheitNr", "BelegDatum", "KreditorNr", "KreditorName", "GewerkCode", "BetragNetto", "BelegText", "ZahlStatus"]
        assert detect_erp_system(headers) == ERPSystem.DOMUS_4000

    def test_domus_4000_billing_column_mapping(self):
        """Billing-module columns should map to canonical fields including vendor_id and cost."""
        row = {
            "ObjektNr": "102",
            "EinheitNr": "502.01",
            "BelegDatum": "15.01.2026",
            "KreditorNr": "50042",
            "KreditorName": "SchimmelEx Sanierung",
            "GewerkCode": "MALER",
            "BetragNetto": "1200.00",
            "BelegText": "Instandsetzung Schimmelbefall",
            "ZahlStatus": "1",
        }
        mapped = map_columns(row, ERPSystem.DOMUS_4000)
        assert mapped["building_id"] == "102"
        assert mapped["unit_id"] == "502.01"
        assert mapped["created_at"] == "15.01.2026"
        assert mapped["category"] == "MALER"
        assert mapped["description"] == "Instandsetzung Schimmelbefall"
        assert mapped["status"] == "1"
        assert mapped["vendor_id"] == "50042"
        assert mapped["cost"] == "1200.00"


class TestIXHausDetection:
    """Tests for iX-Haus detection."""

    def test_detect_ix_haus_signatures(self):
        headers = ["Ticketnr", "Liegenschaft", "Flaeche", "Fachbereich", "Problembeschreibung"]
        assert detect_erp_system(headers) == ERPSystem.IX_HAUS

    def test_detect_ix_haus_unique_identifier(self):
        headers = ["Liegenschaft", "Beschreibung", "Fachbereich"]
        assert detect_erp_system(headers) == ERPSystem.IX_HAUS

    def test_ix_haus_column_mapping(self):
        row = {
            "Ticketnr": "T-500",
            "Liegenschaft": "L300",
            "Flaeche": "F01",
            "Problembeschreibung": "Schimmel im Keller",
            "Fachbereich": "Sanierung",
            "Erfassungsdatum": "2024-03-10",
            "Ticketstatus": "Erfasst",
            "Objektanschrift": "Kellerstr. 3",
            "Melder": "Peter Weber",
            "Mieternr": "M500",
        }
        mapped = map_columns(row, ERPSystem.IX_HAUS)
        assert mapped["ticket_id"] == "T-500"
        assert mapped["building_id"] == "L300"
        assert mapped["unit_id"] == "F01"
        assert mapped["description"] == "Schimmel im Keller"
        assert mapped["category"] == "Sanierung"
        assert mapped["tenant_id"] == "M500"


class TestCasaviDetection:
    """Tests for Casavi detection."""

    def test_detect_casavi_signatures(self):
        headers = ["Vorgang-Nr", "Objekt-ID", "Nachricht", "Thema", "Absender"]
        assert detect_erp_system(headers) == ERPSystem.CASAVI

    def test_detect_casavi_unique_identifier(self):
        headers = ["Vorgang-Nr", "Nachricht", "Absender"]
        assert detect_erp_system(headers) == ERPSystem.CASAVI

    def test_casavi_column_mapping(self):
        row = {
            "Vorgang-Nr": "V-700",
            "Objekt-ID": "O400",
            "Einheit-ID": "E01",
            "Nachricht": "Aufzug defekt",
            "Thema": "Aufzug",
            "Erstellt": "2024-04-20",
            "Vorgangsstatus": "Offen",
            "Objektadresse": "Liftweg 7",
            "Absender": "Maria Huber",
            "Bewohner-ID": "B700",
        }
        mapped = map_columns(row, ERPSystem.CASAVI)
        assert mapped["ticket_id"] == "V-700"
        assert mapped["building_id"] == "O400"
        assert mapped["unit_id"] == "E01"
        assert mapped["description"] == "Aufzug defekt"
        assert mapped["category"] == "Aufzug"
        assert mapped["tenant_id"] == "B700"


class TestNoCrossDetection:
    """Ensure no cross-detection between ERP systems."""

    def test_immoware24_not_detected_as_others(self):
        headers = ["Belegnummer", "Objektnr", "Beschreibung", "Gewerk"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.IMMOWARE24

    def test_haufe_not_detected_as_others(self):
        headers = ["Ticket-ID", "Objekt-Nr", "Beschreibung", "Kategorie", "Erstellt am"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.HAUFE

    def test_unknown_headers_still_unknown(self):
        headers = ["Column1", "Column2", "Column3"]
        result = detect_erp_system(headers)
        assert result == ERPSystem.UNKNOWN


class TestImmoware24UnderscoreVariants:
    """Tests for Immoware24 underscore variant column names."""

    def test_detect_immoware24_underscore_signatures(self):
        """Headers with Vorgang_Nr + Gewerk should detect as Immoware24."""
        headers = ["Vorgang_Nr", "Datum", "Einheit_ID", "Kategorie", "Betreff", "Kreditor_ID", "Netto_Betrag", "Status", "Gewerk"]
        assert detect_erp_system(headers) == ERPSystem.IMMOWARE24

    def test_immoware24_underscore_column_mapping(self):
        """Underscore variant columns map correctly."""
        row = {
            "Vorgang_Nr": "V-99201",
            "Datum": "15.01.2026",
            "Einheit_ID": "10042-01-005",
            "Kategorie": "Instandsetzung",
            "Betreff": "Schimmelbefall Bad",
            "Kreditor_ID": "K-8802",
            "Netto_Betrag": "1200.00",
            "Status": "Abgeschlossen",
            "Gewerk": "Maler",
        }
        mapped = map_columns(row, ERPSystem.IMMOWARE24)
        assert mapped["ticket_id"] == "V-99201"
        assert mapped["unit_id"] == "10042-01-005"
        assert mapped["description"] == "Schimmelbefall Bad"
        # Both Kategorie and Gewerk map to category; first-seen wins
        assert mapped["category"] in ("Instandsetzung", "Maler")
        assert mapped["vendor_id"] == "K-8802"
        assert mapped["cost"] == "1200.00"
        assert mapped["created_at"] == "15.01.2026"
        assert mapped["status"] == "Abgeschlossen"

    def test_building_id_inferred_from_unit_id(self):
        """process_csv infers building_id from unit_id like '10042-01-005' → '10042'."""
        csv_content = (
            "Vorgang_Nr;Datum;Einheit_ID;Kategorie;Betreff;Status;Gewerk\n"
            "V-100;01.01.2026;10042-01-005;Wartung;Test desc;Offen;Maler\n"
        ).encode("utf-8")
        result = process_csv(csv_content)
        assert result.erp_system == ERPSystem.IMMOWARE24
        assert result.valid_rows == 1
        assert result.rows[0]["building_id"] == "10042"
        assert result.rows[0]["unit_id"] == "10042-01-005"


# ---------------------------------------------------------------------------
#  Unknown ERP with custom column mapping
# ---------------------------------------------------------------------------


class TestUnknownERPCustomMapping:
    """Tests for unknown ERP schemas using custom column mapping."""

    def test_process_csv_with_custom_mapping(self):
        """process_csv applies custom_mapping for UNKNOWN ERP schemas."""
        csv_content = (
            "ID;Datum;Liegenschaft;Einheit_ID;Gewerk_Bezeichnung;Beschreibung;Firmenname;Kosten_Netto;Bearbeitungsstand\n"
            "2026-X1;05.01.2026;MUC-01;MUC-01-U05;Dachdecker;Sturmschaden Ziegel;Huber Bedachungen;1850,00;Erledigt\n"
        ).encode("utf-8")

        custom_mapping = {
            "ID": "ticket_id",
            "Datum": "created_at",
            "Liegenschaft": "building_id",
            "Einheit_ID": "unit_id",
            "Gewerk_Bezeichnung": "category",
            "Beschreibung": "description",
            "Firmenname": "vendor_id",
            "Kosten_Netto": "cost",
            "Bearbeitungsstand": "status",
        }

        result = process_csv(csv_content, custom_mapping=custom_mapping)
        assert result.erp_system == ERPSystem.UNKNOWN
        assert result.valid_rows == 1
        assert result.rows[0]["ticket_id"] == "2026-X1"
        assert result.rows[0]["building_id"] == "MUC-01"
        assert result.rows[0]["unit_id"] == "MUC-01-U05"
        assert result.rows[0]["description"] == "Sturmschaden Ziegel"
        assert result.rows[0]["category"] == "Dachdecker"

    def test_process_csv_unknown_without_custom_mapping_fails(self):
        """Without custom_mapping, unknown ERP CSV produces no usable rows."""
        csv_content = (
            "ID;Datum;Liegenschaft;Einheit_ID;Gewerk_Bezeichnung;Beschreibung\n"
            "2026-X1;05.01.2026;MUC-01;MUC-01-U05;Dachdecker;Sturmschaden Ziegel\n"
        ).encode("utf-8")

        result = process_csv(csv_content)
        assert result.erp_system == ERPSystem.UNKNOWN
        # Without custom mapping, columns won't map to canonical fields
        # so the row should fail validation (missing description + ticket_id)
        # or produce empty mapped fields
        if result.rows:
            row = result.rows[0]
            # No canonical field should be populated since no mapping exists
            assert not row.get("ticket_id")
            assert not row.get("building_id")


@pytest.mark.asyncio
async def test_ingest_csv_uses_saved_custom_mappings(
    auth_client: AsyncClient, test_org, async_session: AsyncSession, test_user,
):
    """ingest/csv endpoint should auto-apply saved custom column mappings for unknown ERP."""
    # Pre-save custom mappings for ticket type
    for src, canon in [
        ("ID", "ticket_id"),
        ("Liegenschaft", "building_id"),
        ("Einheit_ID", "unit_id"),
        ("Beschreibung", "description"),
        ("Gewerk_Bezeichnung", "category"),
        ("Datum", "created_at"),
        ("Firmenname", "vendor_id"),
        ("Kosten_Netto", "cost"),
        ("Bearbeitungsstand", "status"),
    ]:
        mapping = CustomColumnMapping(
            org_id=test_org.id,
            source_column=src,
            canonical_field=canon,
            confidence=100,
            confirmed_by=test_user.id,
            mapping_type="ticket",
        )
        async_session.add(mapping)
    await async_session.flush()
    await async_session.commit()

    # Upload the unsupported ERP CSV
    csv_content = (
        "ID;Datum;Liegenschaft;Einheit_ID;Gewerk_Bezeichnung;Beschreibung;Firmenname;Kosten_Netto;Bearbeitungsstand\n"
        "2026-X1;05.01.2026;MUC-01;MUC-01-U05;Dachdecker;Sturmschaden Ziegel;Huber Bedachungen;1850,00;Erledigt\n"
        "2026-X2;12.01.2026;MUC-02;MUC-02-U12;Sanitär;Rohrbruch Strang A;Aqua-Install;4200,00;In Bearbeitung\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("unsupported.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "unknown"
    assert data["new_tickets"] == 2
    assert data["new_buildings"] >= 1

    # Verify tickets were created
    result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    tickets = result.scalars().all()
    assert len(tickets) == 2

    # Verify ticket data was mapped correctly
    ticket_sources = {t.source_id for t in tickets}
    assert "2026-X1" in ticket_sources
    assert "2026-X2" in ticket_sources
