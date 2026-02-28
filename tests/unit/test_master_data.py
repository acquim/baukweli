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
    """Ingest CSV after master data upload → building gets enriched address."""
    # Upload master data for building "102"
    csv_bytes = _make_master_csv(SAMPLE_ROWS[:1])
    await auth_client.post(
        "/api/v1/master-data/upload",
        files={"file": ("master.csv", csv_bytes, "text/csv")},
    )

    # Ingest a Domus 4000 style CSV referencing building "102" (no address column)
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
    assert data["new_buildings"] == 1

    # Check the building got the enriched address
    result = await async_session.execute(
        select(Building).where(Building.erp_id == "102")
    )
    building = result.scalar_one()
    assert building.address == "Musterstr. 1, 10115 Berlin"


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
