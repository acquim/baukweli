"""Tests for master data (Stammdaten) upload and pipeline enrichment."""

import io
import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.models.unit_master import UnitMaster
from src.models.vendor import Vendor


# ---------------------------------------------------------------------------
#  Fixtures
# ---------------------------------------------------------------------------

def _make_master_csv(rows: list[dict[str, str]], delimiter: str = ";") -> bytes:
    """Build a CSV byte string from dicts."""
    header_fields = [
        "building_erp_id", "unit_id", "street_address", "city", "zip_code",
        "tenant_id", "tenant_name", "tenant_email", "tenant_phone",
    ]
    lines = [delimiter.join(header_fields)]
    for row in rows:
        lines.append(delimiter.join(row.get(f, "") for f in header_fields))
    return "\n".join(lines).encode("utf-8")


SAMPLE_ROWS = [
    {
        "building_erp_id": "102",
        "unit_id": "W01",
        "street_address": "Musterstr. 1",
        "city": "Berlin",
        "zip_code": "10115",
        "tenant_name": "Max Mustermann",
    },
    {
        "building_erp_id": "102",
        "unit_id": "W02",
        "street_address": "Musterstr. 1",
        "city": "Berlin",
        "zip_code": "10115",
        "tenant_name": "Anna Schmidt",
    },
    {
        "building_erp_id": "200",
        "unit_id": "W01",
        "street_address": "Beispielweg 5",
        "city": "Muenchen",
        "zip_code": "80331",
        "tenant_name": "Peter Weber",
    },
]


# ---------------------------------------------------------------------------
#  Upload Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upload_happy_path(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload 3 rows → 3 records created."""
    csv_bytes = _make_master_csv(SAMPLE_ROWS)
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 3
    assert data["created"] == 3
    assert data["updated"] == 0
    assert data["errors"] == []

    # Verify records in DB
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id)
    )
    records = list(result.scalars())
    assert len(records) == 3


@pytest.mark.asyncio
async def test_upload_enriches_unknown_buildings(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload enriches buildings with 'Unknown - X' addresses."""
    # Create a building with placeholder address
    building = Building(
        erp_id="102",
        address="Unknown - 102",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    csv_bytes = _make_master_csv(SAMPLE_ROWS)
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["buildings_enriched"] == 1

    # Verify building address was updated
    await async_session.refresh(building)
    assert building.address == "Musterstr. 1, 10115 Berlin"


@pytest.mark.asyncio
async def test_upload_upsert_no_duplicates(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Second upload updates existing records, no duplicates."""
    csv_bytes = _make_master_csv(SAMPLE_ROWS)

    # First upload
    resp1 = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )
    assert resp1.json()["created"] == 3

    # Second upload with same data
    resp2 = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )
    data2 = resp2.json()
    assert data2["created"] == 0
    assert data2["updated"] == 3

    # Verify no duplicates
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id)
    )
    assert len(list(result.scalars())) == 3


@pytest.mark.asyncio
async def test_upload_missing_unit_id_column(auth_client: AsyncClient):
    """Upload with missing unit_id column returns 400."""
    csv_text = "building_erp_id;street_address;city\n102;Musterstr. 1;Berlin\n"
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("bad.csv", csv_text.encode(), "text/csv")},
    )
    assert resp.status_code == 400
    assert "unit_id" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upload_without_building_erp_id_column(auth_client: AsyncClient):
    """Upload without building_erp_id column succeeds — unresolvable rows become errors."""
    csv_text = "unit_id;street_address;city\nW01;Musterstr. 1;Berlin\n"
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("no_building.csv", csv_text.encode(), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    # No matching tickets or buildings exist, so the row can't resolve
    assert data["created"] == 0
    assert len(data["errors"]) == 1
    assert "could not resolve building" in data["errors"][0]


@pytest.mark.asyncio
async def test_upload_infers_building_from_address(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """When building_erp_id column is missing, infer from address match against existing buildings."""
    from datetime import datetime

    # Create a building with a known address
    building = Building(
        erp_id="102",
        address="Musterstr. 1, 10115 Berlin",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Upload CSV without building_erp_id — address should match
    csv_text = "unit_id;street_address;city;zip_code\nW01;Musterstr. 1;Berlin;10115\nW02;Musterstr. 1;Berlin;10115\n"
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("addr_match.csv", csv_text.encode(), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["errors"] == []

    # Verify both resolved to building 102
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id)
    )
    records = list(result.scalars())
    assert len(records) == 2
    assert all(r.building_erp_id == "102" for r in records)


@pytest.mark.asyncio
async def test_upload_infers_building_from_sibling_row(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """When one row resolves via tickets, later rows at the same address also resolve."""
    from datetime import datetime

    # Create a building + ticket so unit W01 resolves via ticket lookup
    building = Building(
        erp_id="102",
        address="Unknown - 102",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    ticket = Ticket(
        building_id=building.id,
        unit_id="W01",
        raw_text="Test",
        description_clean="Test",
        category="GENERAL",
        ticket_created_at=datetime.utcnow(),
        org_id=test_org.id,
    )
    async_session.add(ticket)
    await async_session.flush()

    # Upload: W01 resolves via ticket, W02 has same address so resolves via sibling
    csv_text = "unit_id;street_address;city;zip_code\nW01;Musterstr. 1;Berlin;10115\nW02;Musterstr. 1;Berlin;10115\n"
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("sibling.csv", csv_text.encode(), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["errors"] == []


@pytest.mark.asyncio
async def test_upload_rows_with_missing_values(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Rows missing building_erp_id or unit_id are reported as errors."""
    rows = [
        {"building_erp_id": "", "unit_id": "W01"},  # missing building_erp_id
        {"building_erp_id": "102", "unit_id": ""},    # missing unit_id
        {"building_erp_id": "102", "unit_id": "W03", "street_address": "Good St", "city": "Berlin"},
    ]
    csv_bytes = _make_master_csv(rows)
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("partial.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 1
    assert len(data["errors"]) == 2


@pytest.mark.asyncio
async def test_upload_empty_file(auth_client: AsyncClient):
    """Upload empty file returns 400."""
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
#  List Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_units_pagination(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """List paginates correctly."""
    # Upload data
    csv_bytes = _make_master_csv(SAMPLE_ROWS)
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    resp = await auth_client.get("/api/v1/master-data/units?page=1&page_size=2")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["page"] == 1


@pytest.mark.asyncio
async def test_list_units_filter_building(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Filter by building_erp_id."""
    csv_bytes = _make_master_csv(SAMPLE_ROWS)
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    resp = await auth_client.get("/api/v1/master-data/units?building_erp_id=200")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["building_erp_id"] == "200"


@pytest.mark.asyncio
async def test_list_units_search(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Search by tenant name."""
    csv_bytes = _make_master_csv(SAMPLE_ROWS)
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    resp = await auth_client.get("/api/v1/master-data/units?search=Peter")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["tenant_name"] == "Peter Weber"


# ---------------------------------------------------------------------------
#  Delete Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delete_happy_path(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Delete a record."""
    csv_bytes = _make_master_csv(SAMPLE_ROWS[:1])
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    list_resp = await auth_client.get("/api/v1/master-data/units")
    record_id = list_resp.json()["items"][0]["id"]

    del_resp = await auth_client.delete(f"/api/v1/master-data/units/{record_id}")
    assert del_resp.status_code == 200

    # Verify gone
    list_resp2 = await auth_client.get("/api/v1/master-data/units")
    assert list_resp2.json()["total"] == 0


@pytest.mark.asyncio
async def test_delete_not_found(auth_client: AsyncClient):
    """Delete nonexistent record returns 404."""
    fake_id = str(uuid.uuid4())
    resp = await auth_client.delete(f"/api/v1/master-data/units/{fake_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_org_isolation(
    auth_client: AsyncClient, test_org, async_session: AsyncSession, make_auth_client
):
    """Can't delete records from another org."""
    # Upload data as test_org admin
    csv_bytes = _make_master_csv(SAMPLE_ROWS[:1])
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    list_resp = await auth_client.get("/api/v1/master-data/units")
    record_id = list_resp.json()["items"][0]["id"]

    # Create another org + admin
    from src.models.organization import Organization
    from src.models.user import User, UserRole

    org2 = Organization(name="Other Org", slug="other-org")
    async_session.add(org2)
    await async_session.flush()

    user2 = User(
        auth0_sub="test|other-admin",
        email="admin@other.com",
        name="Other Admin",
        role=UserRole.ADMIN,
        org_id=org2.id,
        is_active=True,
    )
    async_session.add(user2)
    await async_session.flush()
    user2.organization = org2

    other_client = await make_auth_client(user2)
    del_resp = await other_client.delete(f"/api/v1/master-data/units/{record_id}")
    assert del_resp.status_code == 404


# ---------------------------------------------------------------------------
#  RBAC Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_rbac_non_admin_forbidden(make_auth_client, manager_user):
    """Non-admin (PM) user gets 403."""
    client = await make_auth_client(manager_user)
    resp = await client.get("/api/v1/master-data/units")
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
#  Pipeline Integration Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_pipeline_enriches_from_master_data(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Master data upload creates building with enriched address; ticket ingestion reuses it."""
    # Upload master data for building "102" → auto-creates building with address
    csv_bytes = _make_master_csv(SAMPLE_ROWS[:1])
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    upload_data = resp.json()
    assert upload_data["buildings_created"] == 1

    # Verify building was created with real address (not "Unknown - 102")
    result = await async_session.execute(
        select(Building).where(Building.erp_id == "102", Building.org_id == test_org.id)
    )
    building = result.scalar_one()
    assert building.address == "Musterstr. 1, 10115 Berlin"

    # Ingest a Domus 4000 style CSV referencing building "102" → reuses existing building
    domus_csv = (
        "Auftragsnummer;Objekt;Einheit;Auftragstext;Handwerkerleistung;Auftragsdatum;Auftragsstatus\n"
        "A-500;102;W01;Klingelanlage defekt;Elektro;01.02.2024;Neu\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("domus.csv", domus_csv, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_buildings"] == 0  # building already exists from master data
    assert data["new_tickets"] == 1


@pytest.mark.asyncio
async def test_pipeline_vendor_auto_creation(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Ingest Domus CSV with AdressenLFN + Name → vendor auto-created and linked."""
    domus_csv = (
        "Vorgangsnummer;Objekt;Einheit;Auftragstext;Handwerkerleistung;Auftragsdatum;Auftragsstatus;AdressenLFN;Name\n"
        "A-600;300;W01;Sanitaer defekt;Sanitaer;01.03.2024;Neu;50042;SchimmelEx Sanierung\n"
        "A-601;300;W02;Heizung tropft;Heizung;02.03.2024;Neu;50042;SchimmelEx Sanierung\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("domus.csv", domus_csv, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_vendors"] == 1
    assert data["new_tickets"] == 2

    # Verify vendor created
    result = await async_session.execute(
        select(Vendor).where(Vendor.org_id == test_org.id, Vendor.name == "SchimmelEx Sanierung")
    )
    vendor = result.scalar_one()
    assert vendor is not None

    # Verify tickets linked to vendor
    tickets_result = await async_session.execute(
        select(Ticket).where(Ticket.vendor_id == vendor.id)
    )
    tickets = list(tickets_result.scalars())
    assert len(tickets) == 2


@pytest.mark.asyncio
async def test_pipeline_vendor_dedup(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Same vendor across rows → one vendor record (dedup)."""
    domus_csv = (
        "Vorgangsnummer;Objekt;Einheit;Auftragstext;Handwerkerleistung;Auftragsdatum;Auftragsstatus;AdressenLFN;Name\n"
        "A-700;400;W01;Leck im Bad;Sanitaer;01.04.2024;Neu;60001;Meier GmbH\n"
        "A-701;400;W02;Rohr verstopft;Sanitaer;02.04.2024;Neu;60001;Meier GmbH\n"
        "A-702;400;W03;Hahn tropft;Sanitaer;03.04.2024;Neu;60002;Schulz & Co\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("domus.csv", domus_csv, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_vendors"] == 2  # Meier GmbH + Schulz & Co

    # Verify exactly 2 vendors
    result = await async_session.execute(
        select(Vendor).where(Vendor.org_id == test_org.id)
    )
    vendors = list(result.scalars())
    assert len(vendors) == 2


@pytest.mark.asyncio
async def test_aareon_ticket_ingestion_with_master_data(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Aareon ticket CSV: building resolved from Einheit_Nr prefix, address from master data."""
    # Step 1: Upload Aareon master data
    master_csv = (
        "WE_Nr;Gebaude_Nr;Einheit_Nr;Etage;Lage;Strasse;PLZ;Ort;Mieter_ID;Mieter_Name;Mieter_Email\n"
        "1020;001;1020.001.005;02;links;Schillerstraße 13;10115;Berlin;M-9912;Max Mustermann;m.mustermann@email.de\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("aareon_master.csv", master_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["buildings_created"] == 1

    # Step 2: Ingest Aareon ticket CSV — no building column, only Einheit_Nr
    ticket_csv = (
        "Auftrag_Nr;Buchungsdatum;Einheit_Nr;Gewerke_Key;Kurztext;Kreditor_ID;Netto_Betrag;Abrechnungsstatus\n"
        "A-2026-0041;15.01.2026;1020.001.005;MAL;Schimmelbeseitigung Bad;V-50042;1150.00;Abgerechnet\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("aareon_tickets.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "aareon_wodis"
    assert data["new_tickets"] == 1
    # Building already exists from master data upload
    assert data["new_buildings"] == 0

    # Verify ticket linked to correct building with enriched address
    result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    ticket = result.scalar_one()
    assert ticket.unit_id == "1020.001.005"

    bld_result = await async_session.execute(
        select(Building).where(Building.id == ticket.building_id)
    )
    building = bld_result.scalar_one()
    assert building.erp_id == "1020"
    assert building.address == "Schillerstraße 13, 10115 Berlin"


@pytest.mark.asyncio
async def test_upload_german_headers(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload CSV with German ERP headers → records created with correct field values."""
    csv_text = (
        "Liegenschaft_Nr;Einheit_ID;Etage;Nutzer_Name;Nutzer_Email;Strasse;PLZ;Ort\n"
        "10042;10042-01-005;2. OG;Max Mustermann;m.mustermann@email.de;Schillerstraße 12;10115;Berlin\n"
        "20089;20089-01-010;4. OG;Lukas Schmidt;l.schmidt@gmx.net;Kantstraße 4;10623;Berlin\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("german.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 2
    assert data["created"] == 2
    assert data["errors"] == []

    # Verify records in DB
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 2

    r1 = records[0]
    assert r1.building_erp_id == "10042"
    assert r1.unit_id == "10042-01-005"
    assert r1.tenant_name == "Max Mustermann"
    assert r1.tenant_email == "m.mustermann@email.de"
    assert r1.street_address == "Schillerstraße 12"
    assert r1.zip_code == "10115"
    assert r1.city == "Berlin"
    assert r1.floor_level == "2. OG"

    r2 = records[1]
    assert r2.building_erp_id == "20089"
    assert r2.unit_id == "20089-01-010"
    assert r2.tenant_name == "Lukas Schmidt"
    assert r2.floor_level == "4. OG"


@pytest.mark.asyncio
async def test_upload_german_headers_duplicate_alias(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """When both Liegenschaft_Nr and Gebaude_Nr are present, first-wins for building_erp_id."""
    # This CSV mirrors the real immoware24_master_data.csv structure
    csv_text = (
        "Liegenschaft_Nr;Gebaude_Nr;Einheit_ID;Etage;Nutzer_Name;Strasse;PLZ;Ort\n"
        "10042;01;10042-01-005;2. OG;Max Mustermann;Schillerstraße 12;10115;Berlin\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("dup.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 1

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id)
    )
    record = result.scalar_one()
    # Liegenschaft_Nr (10042) should win, not Gebaude_Nr (01)
    assert record.building_erp_id == "10042"
    assert record.unit_id == "10042-01-005"
    assert record.floor_level == "2. OG"


@pytest.mark.asyncio
async def test_upload_aareon_headers(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload CSV with Aareon Wodis headers → Golden Record mapping correct."""
    csv_text = (
        "WE_Nr;Einheit_Nr;Etage;Lage;Mieter_Name;Mieter_Email;Strasse;PLZ;Ort\n"
        "WE-1001;WE1001.01.005;2. OG;links;Max Mustermann;m.mustermann@email.de;Schillerstraße 12;10115;Berlin\n"
        "WE-1001;WE1001.01.006;3. OG;rechts;Petra Probe;p.probe@web.de;Schillerstraße 12;10115;Berlin\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("aareon.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 2
    assert data["created"] == 2
    assert data["errors"] == []

    # Verify records in DB
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 2

    r1 = records[0]
    assert r1.unit_id == "WE1001.01.005"
    # WE_Nr used as building_erp_id fallback (consistent with ticket ingestion)
    assert r1.building_erp_id == "WE-1001"
    assert r1.portfolio_id == "WE-1001"
    assert r1.floor_level == "2. OG"
    assert r1.position == "links"
    assert r1.tenant_name == "Max Mustermann"
    assert r1.tenant_email == "m.mustermann@email.de"
    assert r1.street_address == "Schillerstraße 12"
    assert r1.zip_code == "10115"
    assert r1.city == "Berlin"

    r2 = records[1]
    assert r2.unit_id == "WE1001.01.006"
    assert r2.building_erp_id == "WE-1001"
    assert r2.portfolio_id == "WE-1001"
    assert r2.floor_level == "3. OG"
    assert r2.position == "rechts"
    assert r2.tenant_name == "Petra Probe"


@pytest.mark.asyncio
async def test_upload_aareon_with_gebaude_nr(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Aareon CSV with both WE_Nr and Gebaude_Nr → WE_Nr wins as building_erp_id."""
    # This mirrors the real aareon_master_data.csv structure where Gebaude_Nr is a
    # sub-building number ("001") that should NOT become the building identifier.
    csv_text = (
        "WE_Nr;Gebaude_Nr;Einheit_Nr;Etage;Lage;Strasse;PLZ;Ort;Mieter_ID;Mieter_Name;Mieter_Telefon;Mieter_Email\n"
        "1020;001;1020.001.005;02;links;Schillerstraße 13;10115;Berlin;M-9912;Max Mustermann;+49170111222;m.mustermann@email.de\n"
        "1050;003;1050.003.012;00;mitte;Kantstraße 5;10623;Berlin;M-8821;Lukas Schmidt;+49151000222;l.schmidt@gmx.net\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("aareon.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["errors"] == []

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 2

    # WE_Nr (1020) should be building_erp_id, NOT Gebaude_Nr (001)
    r1 = records[0]
    assert r1.building_erp_id == "1020"
    assert r1.portfolio_id == "1020"
    assert r1.unit_id == "1020.001.005"
    assert r1.floor_level == "02"
    assert r1.position == "links"
    assert r1.tenant_email == "m.mustermann@email.de"

    r2 = records[1]
    assert r2.building_erp_id == "1050"
    assert r2.portfolio_id == "1050"
    assert r2.unit_id == "1050.003.012"


@pytest.mark.asyncio
async def test_full_address_property(async_session: AsyncSession, test_org):
    """UnitMaster.full_address builds correct string."""
    m = UnitMaster(
        building_erp_id="ADDR1", unit_id="U1",
        street_address="Musterstr. 1", city="Berlin", zip_code="10115",
        org_id=test_org.id,
    )
    async_session.add(m)
    await async_session.flush()
    assert m.full_address == "Musterstr. 1, 10115 Berlin"

    # Only city
    m2 = UnitMaster(
        building_erp_id="ADDR2", unit_id="U2",
        street_address=None, city="Berlin", zip_code=None,
        org_id=test_org.id,
    )
    async_session.add(m2)
    await async_session.flush()
    assert m2.full_address == "Berlin"

    # Nothing
    m3 = UnitMaster(
        building_erp_id="ADDR3", unit_id="U3",
        street_address=None, city=None, zip_code=None,
        org_id=test_org.id,
    )
    async_session.add(m3)
    await async_session.flush()
    assert m3.full_address is None


# ---------------------------------------------------------------------------
#  Haufe axera Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upload_haufe_happy_path(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload Haufe axera CSV → composite building IDs, area, tenant data correct."""
    csv_text = (
        "Liegenschaft_ID;Gebaude_ID;ME_Nummer;Strasse;PLZ;Ort;Nutzer_Name;Kontakt_Email;Kontakt_Tel;Flaeche\n"
        "H-100;G-01;H100-G01-001;Goethestraße 5;10117;Berlin;Hans Meier;h.meier@email.de;+491701111;65,50\n"
        "H-100;G-01;H100-G01-002;Goethestraße 5;10117;Berlin;Petra Probe;p.probe@web.de;+491702222;72,00\n"
        "H-200;G-01;H200-G01-001;Kantstraße 10;10623;Berlin;Lukas Schmidt;l.schmidt@gmx.net;+491703333;55,20\n"
        "H-200;G-02;H200-G02-001;Kantstraße 12;10623;Berlin;Anna Schulz;a.schulz@t-online.de;+491704444;88,75\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("haufe.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 4
    assert data["created"] == 4
    assert data["errors"] == []
    # 3 distinct composite buildings: H-100-G-01, H-200-G-01, H-200-G-02
    assert data["buildings_created"] == 3

    # Verify records in DB
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 4

    # Check composite building IDs — G-01 under H-100 and H-200 are different buildings
    building_ids = sorted({r.building_erp_id for r in records})
    assert building_ids == ["H-100-G-01", "H-200-G-01", "H-200-G-02"]

    # Check first record details
    r1 = next(r for r in records if r.unit_id == "H100-G01-001")
    assert r1.building_erp_id == "H-100-G-01"
    assert r1.tenant_name == "Hans Meier"
    assert r1.tenant_email == "h.meier@email.de"
    assert r1.tenant_phone == "+491701111"
    assert r1.unit_area_sqm == 65.5
    assert r1.street_address == "Goethestraße 5"
    assert r1.portfolio_id == "H-100"

    # Check area with no decimal part
    r2 = next(r for r in records if r.unit_id == "H100-G01-002")
    assert r2.unit_area_sqm == 72.0

    # Check area with German decimal
    r3 = next(r for r in records if r.unit_id == "H200-G01-001")
    assert r3.unit_area_sqm == 55.2

    r4 = next(r for r in records if r.unit_id == "H200-G02-001")
    assert r4.building_erp_id == "H-200-G-02"
    assert r4.unit_area_sqm == 88.75


@pytest.mark.asyncio
async def test_upload_vacant_filtering(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """VACANT/N/A/LEER tenant values are stored as None."""
    csv_text = (
        "building_erp_id;unit_id;tenant_id;tenant_name;tenant_email;tenant_phone\n"
        "500;U-01;VACANT;VACANT;N/A;-\n"
        "500;U-02;LEER;LEERSTAND;--;--\n"
        "500;U-03;T-100;Real Tenant;real@email.de;+49170000\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("vacant.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 3
    assert data["errors"] == []

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())

    # U-01: all VACANT/N/A → None
    r1 = next(r for r in records if r.unit_id == "U-01")
    assert r1.tenant_id is None
    assert r1.tenant_name is None
    assert r1.tenant_email is None
    assert r1.tenant_phone is None

    # U-02: LEER/LEERSTAND/-- → None
    r2 = next(r for r in records if r.unit_id == "U-02")
    assert r2.tenant_id is None
    assert r2.tenant_name is None
    assert r2.tenant_email is None
    assert r2.tenant_phone is None

    # U-03: real values preserved
    r3 = next(r for r in records if r.unit_id == "U-03")
    assert r3.tenant_id == "T-100"
    assert r3.tenant_name == "Real Tenant"
    assert r3.tenant_email == "real@email.de"
    assert r3.tenant_phone == "+49170000"


@pytest.mark.asyncio
async def test_upload_german_decimal_area(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """German decimal comma in unit_area_sqm → parsed correctly."""
    csv_text = (
        "building_erp_id;unit_id;unit_area_sqm\n"
        "600;U-01;65,50\n"
        "600;U-02;100.25\n"
        "600;U-03;\n"
        "600;U-04;abc\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("area.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 4

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())

    r1 = next(r for r in records if r.unit_id == "U-01")
    assert r1.unit_area_sqm == 65.5

    r2 = next(r for r in records if r.unit_id == "U-02")
    assert r2.unit_area_sqm == 100.25

    r3 = next(r for r in records if r.unit_id == "U-03")
    assert r3.unit_area_sqm is None

    r4 = next(r for r in records if r.unit_id == "U-04")
    assert r4.unit_area_sqm is None


@pytest.mark.asyncio
async def test_upload_haufe_does_not_break_aareon_compat(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Aareon CSV with WE_Nr + Gebaude_Nr still works (portfolio_id overrides, no composite)."""
    # This is a duplicate of test_upload_aareon_with_gebaude_nr but ensures
    # the composite logic doesn't regress Aareon behavior.
    csv_text = (
        "WE_Nr;Gebaude_Nr;Einheit_Nr;Strasse;PLZ;Ort;Mieter_Name\n"
        "1020;001;1020.001.005;Schillerstraße 13;10115;Berlin;Max Mustermann\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("aareon.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 1

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id)
    )
    record = result.scalar_one()
    # WE_Nr (1020) should win — NOT composite "1020-001"
    assert record.building_erp_id == "1020"
    assert record.portfolio_id == "1020"


# ---------------------------------------------------------------------------
#  Haufe axera Ticket Ingestion Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_haufe_axera_detection(auth_client: AsyncClient):
    """Haufe axera CSV headers are correctly detected."""
    from src.services.csv_handler.schema_detector import detect_erp_system
    from src.services.csv_handler.column_maps import ERPSystem

    headers = ["Vorgang_ID", "Belegdatum", "ME_Nummer", "Gewerk_Code", "Kurztext", "Kreditor_Nr", "Netto_Betrag", "Buchungsstatus", "Prioritaet"]
    assert detect_erp_system(headers) == ERPSystem.HAUFE_AXERA


@pytest.mark.asyncio
async def test_haufe_axera_column_mapping():
    """Haufe axera columns map to canonical fields."""
    from src.services.csv_handler.column_maps import ERPSystem, map_columns

    row = {
        "Vorgang_ID": "V-AX-10255",
        "Belegdatum": "12.01.2026",
        "ME_Nummer": "ME-00101",
        "Gewerk_Code": "MAL",
        "Kurztext": "Schimmelbeseitigung",
        "Kreditor_Nr": "K-9901",
        "Netto_Betrag": "1240.50",
        "Buchungsstatus": "Gebucht",
        "Prioritaet": "Hoch",
    }
    mapped = map_columns(row, ERPSystem.HAUFE_AXERA)
    assert mapped["ticket_id"] == "V-AX-10255"
    assert mapped["created_at"] == "12.01.2026"
    assert mapped["unit_id"] == "ME-00101"
    assert mapped["category"] == "MAL"
    assert mapped["description"] == "Schimmelbeseitigung"
    assert mapped["vendor_id"] == "K-9901"
    assert mapped["cost"] == "1240.50"
    assert mapped["status"] == "Gebucht"


@pytest.mark.asyncio
async def test_haufe_axera_csv_no_building_inference():
    """Haufe axera CSV: building_id NOT inferred from ME_Nummer (ME-00101 should NOT → ME)."""
    from src.services.csv_handler.processor import process_csv

    csv_content = (
        "Vorgang_ID;Belegdatum;ME_Nummer;Gewerk_Code;Kurztext;Kreditor_Nr;Netto_Betrag;Buchungsstatus;Prioritaet\n"
        "V-AX-10255;12.01.2026;ME-00101;MAL;Schimmelbeseitigung;K-9901;1240.50;Gebucht;Hoch\n"
    ).encode("utf-8")
    result = process_csv(csv_content)
    assert result.erp_system.value == "haufe_axera"
    assert result.valid_rows == 1
    # building_id should be None — not "ME" from splitting ME-00101
    assert result.rows[0]["building_id"] is None
    assert result.rows[0]["unit_id"] == "ME-00101"


@pytest.mark.asyncio
async def test_haufe_axera_ticket_ingestion_with_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """Upload Haufe master data → ingest Haufe ticket CSV → building resolved from unit_master."""
    # Step 1: Upload Haufe axera master data
    master_csv = (
        "Liegenschaft_ID;Gebaude_ID;ME_Nummer;Strasse;PLZ;Ort;Nutzer_Name;Kontakt_Email\n"
        "H-100;G-01;ME-00101;Goethestraße 5;10117;Berlin;Hans Meier;h.meier@email.de\n"
        "H-100;G-01;ME-00102;Goethestraße 5;10117;Berlin;Petra Probe;p.probe@web.de\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("haufe_master.csv", master_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    master_data = resp.json()
    assert master_data["created"] == 2
    assert master_data["buildings_created"] == 1  # Both units in same composite building

    # Verify unit_master records exist with correct building_erp_id
    um_result = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.unit_id == "ME-00101",
        )
    )
    um = um_result.scalar_one()
    assert um.building_erp_id == "H-100-G-01"

    # Step 2: Ingest Haufe axera ticket CSV — only ME_Nummer, no building column
    ticket_csv = (
        "Vorgang_ID;Belegdatum;ME_Nummer;Gewerk_Code;Kurztext;Kreditor_Nr;Netto_Betrag;Buchungsstatus;Prioritaet\n"
        "V-AX-10255;12.01.2026;ME-00101;MAL;Schimmelbeseitigung;K-9901;1240.50;Gebucht;Hoch\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("haufe_tickets.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "haufe_axera"
    assert data["new_tickets"] == 1
    assert data["new_buildings"] == 0  # building already exists from master data

    # Verify ticket linked to the correct building
    ticket_result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    ticket = ticket_result.scalar_one()
    assert ticket.unit_id == "ME-00101"

    bld_result = await async_session.execute(
        select(Building).where(Building.id == ticket.building_id)
    )
    building = bld_result.scalar_one()
    assert building.erp_id == "H-100-G-01"
    assert "Goethestraße 5" in building.address


@pytest.mark.asyncio
async def test_haufe_axera_ticket_without_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """Haufe ticket CSV without prior master data → rows with unresolvable unit_id reported as errors."""
    ticket_csv = (
        "Vorgang_ID;Belegdatum;ME_Nummer;Gewerk_Code;Kurztext;Kreditor_Nr;Netto_Betrag;Buchungsstatus;Prioritaet\n"
        "V-AX-10255;12.01.2026;ME-00101;MAL;Schimmelbeseitigung;K-9901;1240.50;Gebucht;Hoch\n"
        "V-AX-10256;13.01.2026;ME-00102;SAN;Rohr verstopft;K-9902;850.00;Offen;Normal\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("haufe_tickets.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    # No master data → building_id can't be resolved → rows become errors
    assert data["new_tickets"] == 0
    assert len(data["errors"]) == 2
    assert any("building_id" in e.lower() or "building" in e.lower() for e in data["errors"])


# ---------------------------------------------------------------------------
#  Casavi Ticket Ingestion Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_casavi_tickets_detection():
    """Casavi Service-Ticket CSV headers are correctly detected."""
    from src.services.csv_handler.schema_detector import detect_erp_system
    from src.services.csv_handler.column_maps import ERPSystem

    headers = ["Ticket_ID", "Created_At", "Unit_ID", "Category", "Subject", "Vendor_Name", "Net_Amount", "Status", "Source"]
    assert detect_erp_system(headers) == ERPSystem.CASAVI_TICKETS


@pytest.mark.asyncio
async def test_casavi_tickets_column_mapping():
    """Casavi ticket columns map to canonical fields."""
    from src.services.csv_handler.column_maps import ERPSystem, map_columns

    row = {
        "Ticket_ID": "CAS-TK-9001",
        "Created_At": "10.01.2026",
        "Unit_ID": "U-7700-101",
        "Category": "Water Damage",
        "Subject": "Moisture in Bathroom",
        "Vendor_Name": "Plumb-Pro GmbH",
        "Net_Amount": "1150.00",
        "Status": "Closed",
        "Source": "App_Tenant",
    }
    mapped = map_columns(row, ERPSystem.CASAVI_TICKETS)
    assert mapped["ticket_id"] == "CAS-TK-9001"
    assert mapped["created_at"] == "10.01.2026"
    assert mapped["unit_id"] == "U-7700-101"
    assert mapped["category"] == "Water Damage"
    assert mapped["description"] == "Moisture in Bathroom"
    assert mapped["vendor_id"] == "Plumb-Pro GmbH"
    assert mapped["cost"] == "1150.00"
    assert mapped["status"] == "Closed"


@pytest.mark.asyncio
async def test_casavi_tickets_csv_no_building_inference():
    """Casavi ticket CSV: building_id NOT inferred from Unit_ID (U-7700-101 should NOT → U)."""
    from src.services.csv_handler.processor import process_csv

    csv_content = (
        "Ticket_ID;Created_At;Unit_ID;Category;Subject;Vendor_Name;Net_Amount;Status;Source\n"
        "CAS-TK-9001;10.01.2026;U-7700-101;Water Damage;Moisture in Bathroom;Plumb-Pro GmbH;1150.00;Closed;App_Tenant\n"
    ).encode("utf-8")
    result = process_csv(csv_content)
    assert result.erp_system.value == "casavi_tickets"
    assert result.valid_rows == 1
    assert result.rows[0]["building_id"] is None
    assert result.rows[0]["unit_id"] == "U-7700-101"


@pytest.mark.asyncio
async def test_casavi_ticket_ingestion_with_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """Upload Casavi master data → ingest Casavi ticket CSV → building resolved from unit_master."""
    # Step 1: Upload Casavi master data
    master_csv = (
        "Property_ID;Building_Name;Unit_ID;Floor;Position;Street;Zip;City;Tenant_ID;Tenant_Name;Phone;Email;Portal_Status\n"
        "C-7700;Haus A;U-7700-101;1. OG;Links;Berliner Straße 45;10715;Berlin;T-1001;Markus Weber;+49301234567;m.weber@casavi-app.de;Invited\n"
        "C-7700;Haus B;U-7700-202;2. OG;Rechts;Berliner Straße 47;10715;Berlin;T-1002;Julia Fischer;+49307654321;j.fischer@gmail.com;Active\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("casavi_master.csv", master_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    master_data = resp.json()
    assert master_data["created"] == 2
    # Two distinct composite buildings: C-7700-Haus A, C-7700-Haus B
    assert master_data["buildings_created"] == 2

    # Verify unit_master records exist
    um_result = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.unit_id == "U-7700-101",
        )
    )
    um = um_result.scalar_one()
    assert um.building_erp_id == "C-7700-Haus A"

    # Step 2: Ingest Casavi ticket CSV — only Unit_ID, no building column
    ticket_csv = (
        "Ticket_ID;Created_At;Unit_ID;Category;Subject;Vendor_Name;Net_Amount;Status;Source\n"
        "CAS-TK-9001;10.01.2026;U-7700-101;Water Damage;Moisture in Bathroom;Plumb-Pro GmbH;1150.00;Closed;App_Tenant\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("casavi_tickets.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "casavi_tickets"
    assert data["new_tickets"] == 1
    assert data["new_buildings"] == 0  # building already exists from master data

    # Verify ticket linked to the correct building
    ticket_result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    ticket = ticket_result.scalar_one()
    assert ticket.unit_id == "U-7700-101"

    bld_result = await async_session.execute(
        select(Building).where(Building.id == ticket.building_id)
    )
    building = bld_result.scalar_one()
    assert building.erp_id == "C-7700-Haus A"
    assert "Berliner Straße 45" in building.address


@pytest.mark.asyncio
async def test_casavi_ticket_without_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """Casavi ticket CSV without prior master data → rows with unresolvable unit_id reported as errors."""
    ticket_csv = (
        "Ticket_ID;Created_At;Unit_ID;Category;Subject;Vendor_Name;Net_Amount;Status;Source\n"
        "CAS-TK-9001;10.01.2026;U-7700-101;Water Damage;Moisture in Bathroom;Plumb-Pro GmbH;1150.00;Closed;App_Tenant\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("casavi_tickets.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_tickets"] == 0
    assert len(data["errors"]) == 1
    assert any("building_id" in e.lower() or "building" in e.lower() for e in data["errors"])


@pytest.mark.asyncio
async def test_upload_casavi_german_headers(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload Casavi German-language master data with Hausnummer split and Gebaeude_Name composite."""
    csv_text = (
        "Liegenschaft_ID;Gebaeude_Name;Einheit_ID;Etage;Lage;Strasse;Hausnummer;PLZ;Ort;Nutzer_Name;Portal_Status\n"
        "C-9920;Vorderhaus;U-9920-01;EG;Links;Prenzlauer Allee;44;10405;Berlin;Thomas Müller;Aktiv\n"
        "C-9920;Seitenflügel;U-9920-42;3. OG;Mitte;Prenzlauer Allee;44a;10405;Berlin;Sabine Fischer;Eingeladen\n"
        "C-1044;Wohnpark Süd;U-1044-105;1. OG;Rechts;Teltower Damm;12;14169;Berlin;Andreas Schmidt;Aktiv\n"
        "C-5531;Gartenhaus;U-5531-002;HP;Links;Sonnenallee;182;12059;Berlin;VACANT;Inaktiv\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("casavi_de.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 4
    assert data["created"] == 4
    assert data["errors"] == []
    # 4 distinct composite buildings
    assert data["buildings_created"] == 4

    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 4

    # Verify composite building IDs
    building_ids = sorted({r.building_erp_id for r in records})
    assert building_ids == ["C-1044-Wohnpark Süd", "C-5531-Gartenhaus", "C-9920-Seitenflügel", "C-9920-Vorderhaus"]

    # Verify Hausnummer was concatenated with Strasse
    r1 = next(r for r in records if r.unit_id == "U-9920-01")
    assert r1.building_erp_id == "C-9920-Vorderhaus"
    assert r1.street_address == "Prenzlauer Allee 44"
    assert r1.zip_code == "10405"
    assert r1.city == "Berlin"
    assert r1.floor_level == "EG"
    assert r1.position == "Links"
    assert r1.tenant_name == "Thomas Müller"
    assert r1.portfolio_id == "C-9920"

    # Verify Hausnummer with letter suffix
    r2 = next(r for r in records if r.unit_id == "U-9920-42")
    assert r2.street_address == "Prenzlauer Allee 44a"
    assert r2.building_erp_id == "C-9920-Seitenflügel"

    # Verify VACANT tenant is filtered
    r4 = next(r for r in records if r.unit_id == "U-5531-002")
    assert r4.tenant_name is None


@pytest.mark.asyncio
async def test_casavi_german_tickets_detection():
    """Casavi German Vorgangs-Export headers are detected as casavi_tickets."""
    from src.services.csv_handler.schema_detector import detect_erp_system
    from src.services.csv_handler.column_maps import ERPSystem

    headers = ["Vorgang_ID", "Erstellt_am", "Einheit_ID", "Kategorie", "Betreff", "Dienstleister", "Netto_Betrag", "Status", "Quelle"]
    assert detect_erp_system(headers) == ERPSystem.CASAVI_TICKETS


@pytest.mark.asyncio
async def test_casavi_german_tickets_column_mapping():
    """Casavi German ticket columns map to canonical fields."""
    from src.services.csv_handler.column_maps import ERPSystem, map_columns

    row = {
        "Vorgang_ID": "CAS-V-10022",
        "Erstellt_am": "05.01.2026",
        "Einheit_ID": "U-9920-01",
        "Kategorie": "Wasserschaden",
        "Betreff": "Leckage Bad (Altbau)",
        "Dienstleister": "Rohr-Fix GmbH",
        "Netto_Betrag": "1420.00",
        "Status": "Abgeschlossen",
        "Quelle": "App_Mieter",
    }
    mapped = map_columns(row, ERPSystem.CASAVI_TICKETS)
    assert mapped["ticket_id"] == "CAS-V-10022"
    assert mapped["created_at"] == "05.01.2026"
    assert mapped["unit_id"] == "U-9920-01"
    assert mapped["category"] == "Wasserschaden"
    assert mapped["description"] == "Leckage Bad (Altbau)"
    assert mapped["vendor_id"] == "Rohr-Fix GmbH"
    assert mapped["cost"] == "1420.00"
    assert mapped["status"] == "Abgeschlossen"


@pytest.mark.asyncio
async def test_casavi_german_ticket_ingestion_with_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """German Casavi master data → German Casavi ticket CSV → building resolved from unit_master."""
    # Step 1: Upload German Casavi master data
    master_csv = (
        "Liegenschaft_ID;Gebaeude_Name;Einheit_ID;Etage;Lage;Strasse;Hausnummer;PLZ;Ort;Nutzer_Name;Portal_Status\n"
        "C-9920;Vorderhaus;U-9920-01;EG;Links;Prenzlauer Allee;44;10405;Berlin;Thomas Müller;Aktiv\n"
        "C-9920;Seitenflügel;U-9920-42;3. OG;Mitte;Prenzlauer Allee;44a;10405;Berlin;Sabine Fischer;Eingeladen\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("casavi_master.csv", master_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 2

    # Step 2: Ingest German Casavi ticket CSV
    ticket_csv = (
        "Vorgang_ID;Erstellt_am;Einheit_ID;Kategorie;Betreff;Dienstleister;Netto_Betrag;Status;Quelle\n"
        "CAS-V-10022;05.01.2026;U-9920-01;Wasserschaden;Leckage Bad (Altbau);Rohr-Fix GmbH;1420.00;Abgeschlossen;App_Mieter\n"
        "CAS-V-10061;15.01.2026;U-9920-42;Heizung;Heizkörper bleibt kalt;Wärme-Spezis;180.00;Offen;App_Mieter\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("vorgangsliste.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "casavi_tickets"
    assert data["new_tickets"] == 2
    assert data["new_buildings"] == 0

    # Verify tickets linked to correct buildings
    tickets_result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id).order_by(Ticket.unit_id)
    )
    tickets = list(tickets_result.scalars())
    assert len(tickets) == 2

    # U-9920-01 → C-9920-Vorderhaus (Prenzlauer Allee 44)
    t1 = next(t for t in tickets if t.unit_id == "U-9920-01")
    bld1 = (await async_session.execute(select(Building).where(Building.id == t1.building_id))).scalar_one()
    assert bld1.erp_id == "C-9920-Vorderhaus"
    assert "Prenzlauer Allee 44" in bld1.address

    # U-9920-42 → C-9920-Seitenflügel (Prenzlauer Allee 44a)
    t2 = next(t for t in tickets if t.unit_id == "U-9920-42")
    bld2 = (await async_session.execute(select(Building).where(Building.id == t2.building_id))).scalar_one()
    assert bld2.erp_id == "C-9920-Seitenflügel"
    assert "Prenzlauer Allee 44a" in bld2.address


# ---------------------------------------------------------------------------
#  ix-Haus (CREM Solutions) Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upload_ix_haus_happy_path(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Upload ix-Haus objektstamm CSV → composite WE-Haus building IDs, area, tenant parsed correctly."""
    csv_text = (
        "Mandant;WE;Haus;Etage;Lage;Einheit;Strasse;PLZ;Ort;Mieter_Name;Nutzungsart;Fläche_m2\n"
        "100;0520;01;02;Links;0520.01.0201;Reeperbahn 120;20359;Hamburg;Klaus Janssen;Wohnen;68,50\n"
        "100;0520;02;00;Rechts;0520.02.0002;Große Freiheit 4;22767;Hamburg;Svenja Peters;Gewerbe;112,00\n"
        "200;0815;01;05;Voll;0815.01.0501;Jungfernstieg 15;20354;Hamburg;Consulting GmbH;Gewerbe;245,00\n"
        "200;0890;01;01;Mitte;0890.01.0102;Mönckebergstraße 1;20095;Hamburg;VACANT;Wohnen;42,15\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("objektstamm.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total_rows"] == 4
    assert data["created"] == 4
    assert data["errors"] == []
    # 4 distinct composite buildings: 0520-01, 0520-02, 0815-01, 0890-01
    assert data["buildings_created"] == 4

    # Verify records in DB
    result = await async_session.execute(
        select(UnitMaster).where(UnitMaster.org_id == test_org.id).order_by(UnitMaster.unit_id)
    )
    records = list(result.scalars())
    assert len(records) == 4

    # Check composite building IDs — WE 0520 has two distinct buildings (Haus 01 + 02)
    building_ids = sorted({r.building_erp_id for r in records})
    assert building_ids == ["0520-01", "0520-02", "0815-01", "0890-01"]

    # Check first record details
    r1 = next(r for r in records if r.unit_id == "0520.01.0201")
    assert r1.building_erp_id == "0520-01"
    assert r1.street_address == "Reeperbahn 120"
    assert r1.zip_code == "20359"
    assert r1.city == "Hamburg"
    assert r1.floor_level == "02"
    assert r1.position == "Links"
    assert r1.tenant_name == "Klaus Janssen"
    assert r1.unit_area_sqm == 68.5
    assert r1.portfolio_id == "0520"

    # Check second building under same WE
    r2 = next(r for r in records if r.unit_id == "0520.02.0002")
    assert r2.building_erp_id == "0520-02"
    assert r2.street_address == "Große Freiheit 4"
    assert r2.unit_area_sqm == 112.0

    # Check VACANT tenant → None
    r4 = next(r for r in records if r.unit_id == "0890.01.0102")
    assert r4.building_erp_id == "0890-01"
    assert r4.tenant_name is None
    assert r4.unit_area_sqm == 42.15


@pytest.mark.asyncio
async def test_ix_haus_ticket_ingestion_with_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """Upload ix-Haus master data → ingest ix-Haus ticket CSV → building resolved from unit_master."""
    # Step 1: Upload ix-Haus master data
    master_csv = (
        "Mandant;WE;Haus;Etage;Lage;Einheit;Strasse;PLZ;Ort;Mieter_Name;Fläche_m2\n"
        "100;0520;01;02;Links;0520.01.0201;Reeperbahn 120;20359;Hamburg;Klaus Janssen;68,50\n"
        "100;0520;02;00;Rechts;0520.02.0002;Große Freiheit 4;22767;Hamburg;Svenja Peters;112,00\n"
    )
    resp = await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("objektstamm.csv", master_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    master_data = resp.json()
    assert master_data["created"] == 2
    # Two distinct buildings: 0520-01, 0520-02
    assert master_data["buildings_created"] == 2

    # Verify unit_master records with composite building IDs
    um_result = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.unit_id == "0520.01.0201",
        )
    )
    um = um_result.scalar_one()
    assert um.building_erp_id == "0520-01"

    # Step 2: Ingest ix-Haus Instandhaltungsmodul CSV — only Einheit, no building column
    ticket_csv = (
        "Vorgang_Nr;Belegdatum;Einheit;Gewerk;Kurztext;Kreditor_ID;Betrag_Netto;Status;Prioritaet\n"
        "V-2026-8801;12.01.2026;0520.01.0201;MAL;Malerarbeiten Feuchtraum;K-10442;1150,00;Gebucht;Hoch\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("vorgangs_buchungen.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["erp_system"] == "ix_haus"
    assert data["new_tickets"] == 1
    assert data["new_buildings"] == 0  # building already exists from master data

    # Verify ticket linked to the correct composite building (0520-01, not just 0520)
    ticket_result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    ticket = ticket_result.scalar_one()
    assert ticket.unit_id == "0520.01.0201"

    bld_result = await async_session.execute(
        select(Building).where(Building.id == ticket.building_id)
    )
    building = bld_result.scalar_one()
    assert building.erp_id == "0520-01"
    assert "Reeperbahn 120" in building.address


@pytest.mark.asyncio
async def test_ix_haus_deferred_building_resolution():
    """ix-Haus Instandhaltungsmodul CSV: building_id NOT inferred from Einheit (no building column)."""
    from src.services.csv_handler.processor import process_csv

    csv_content = (
        "Vorgang_Nr;Belegdatum;Einheit;Gewerk;Kurztext;Kreditor_ID;Betrag_Netto;Status;Prioritaet\n"
        "V-2026-8801;12.01.2026;0520.01.0201;MAL;Malerarbeiten Feuchtraum;K-10442;1150,00;Gebucht;Hoch\n"
    ).encode("utf-8")
    result = process_csv(csv_content)
    assert result.erp_system.value == "ix_haus"
    assert result.valid_rows == 1
    # building_id should be None — not "0520" from splitting 0520.01.0201
    # The pipeline's Step 1.5 unit_master lookup resolves the correct composite building
    assert result.rows[0]["building_id"] is None
    assert result.rows[0]["unit_id"] == "0520.01.0201"


@pytest.mark.asyncio
async def test_ix_haus_instandhaltungsmodul_detection():
    """ix-Haus Instandhaltungsmodul headers are correctly detected."""
    from src.services.csv_handler.schema_detector import detect_erp_system
    from src.services.csv_handler.column_maps import ERPSystem

    headers = ["Vorgang_Nr", "Belegdatum", "Einheit", "Gewerk", "Kurztext", "Kreditor_ID", "Betrag_Netto", "Status", "Prioritaet"]
    assert detect_erp_system(headers) == ERPSystem.IX_HAUS


@pytest.mark.asyncio
async def test_ix_haus_instandhaltungsmodul_column_mapping():
    """ix-Haus Instandhaltungsmodul columns map to canonical fields."""
    from src.services.csv_handler.column_maps import ERPSystem, map_columns

    row = {
        "Vorgang_Nr": "V-2026-8801",
        "Belegdatum": "12.01.2026",
        "Einheit": "0520.01.0201",
        "Gewerk": "MAL",
        "Kurztext": "Malerarbeiten Feuchtraum",
        "Kreditor_ID": "K-10442",
        "Betrag_Netto": "1150,00",
        "Status": "Gebucht",
        "Prioritaet": "Hoch",
    }
    mapped = map_columns(row, ERPSystem.IX_HAUS)
    assert mapped["ticket_id"] == "V-2026-8801"
    assert mapped["created_at"] == "12.01.2026"
    assert mapped["unit_id"] == "0520.01.0201"
    assert mapped["category"] == "MAL"
    assert mapped["description"] == "Malerarbeiten Feuchtraum"
    assert mapped["vendor_id"] == "K-10442"
    assert mapped["cost"] == "1150,00"
    assert mapped["status"] == "Gebucht"


@pytest.mark.asyncio
async def test_ix_haus_ticket_without_master_data(
    auth_client: AsyncClient, test_org, async_session: AsyncSession,
):
    """ix-Haus Instandhaltungsmodul CSV without master data → unresolvable rows reported as errors."""
    ticket_csv = (
        "Vorgang_Nr;Belegdatum;Einheit;Gewerk;Kurztext;Kreditor_ID;Betrag_Netto;Status;Prioritaet\n"
        "V-2026-8801;12.01.2026;0520.01.0201;MAL;Malerarbeiten Feuchtraum;K-10442;1150,00;Gebucht;Hoch\n"
        "V-2026-8842;15.01.2026;0520.02.0002;ELE;E-Check Ladeneinheit;K-10991;420,00;Gebucht;Standard\n"
    )
    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("vorgangs_buchungen.csv", ticket_csv.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    # No master data → building_id can't be resolved → rows become errors
    assert data["new_tickets"] == 0
    assert len(data["errors"]) == 2
    assert any("building_id" in e.lower() or "building" in e.lower() for e in data["errors"])
