"""Tests for BuildingErpAlias model and cross-ERP alias ingestion logic."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.building_erp_alias import BuildingErpAlias
from src.models.ticket import Ticket, TicketStatus
from src.models.unit_master import UnitMaster


# ---------------------------------------------------------------------------
#  Model Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_alias_created_with_building(async_session: AsyncSession, test_org):
    """Creating a BuildingErpAlias and linking it to a building works."""
    building = Building(
        erp_id="102",
        address="Musterstr. 1, Berlin",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id,
        erp_id="102",
        erp_system="domus_4000",
        org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    # Verify
    result = await async_session.execute(
        select(BuildingErpAlias).where(BuildingErpAlias.org_id == test_org.id)
    )
    aliases = list(result.scalars())
    assert len(aliases) == 1
    assert aliases[0].erp_id == "102"
    assert aliases[0].erp_system == "domus_4000"
    assert aliases[0].building_id == building.id


@pytest.mark.asyncio
async def test_alias_relationship_from_building(async_session: AsyncSession, test_org):
    """Building.erp_aliases relationship loads correctly."""
    building = Building(
        erp_id="BLD-1",
        address="Teststr. 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    alias1 = BuildingErpAlias(
        building_id=building.id, erp_id="102", erp_system="domus_4000", org_id=test_org.id,
    )
    alias2 = BuildingErpAlias(
        building_id=building.id, erp_id="DE-102", erp_system="aareon_wodis", org_id=test_org.id,
    )
    async_session.add_all([alias1, alias2])
    await async_session.flush()

    # Refresh building to load relationship
    await async_session.refresh(building)
    assert len(building.erp_aliases) == 2
    erp_ids = {a.erp_id for a in building.erp_aliases}
    assert erp_ids == {"102", "DE-102"}


@pytest.mark.asyncio
async def test_per_org_uniqueness_enforced(async_session: AsyncSession, test_org):
    """Same erp_id in same org is rejected by unique constraint."""
    building = Building(erp_id="200", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias1 = BuildingErpAlias(
        building_id=building.id, erp_id="200", org_id=test_org.id,
    )
    async_session.add(alias1)
    await async_session.flush()

    # Second alias with same erp_id in same org should fail
    alias2 = BuildingErpAlias(
        building_id=building.id, erp_id="200", org_id=test_org.id,
    )
    async_session.add(alias2)

    with pytest.raises(Exception):
        await async_session.flush()
    await async_session.rollback()


@pytest.mark.asyncio
async def test_same_erp_id_different_orgs_allowed(async_session: AsyncSession, test_org):
    """Same erp_id in different orgs is allowed (per-org uniqueness)."""
    from src.models.organization import Organization

    org2 = Organization(name="Org 2", slug="org-2")
    async_session.add(org2)
    await async_session.flush()

    b1 = Building(erp_id="102", address="Addr 1", org_id=test_org.id)
    b2 = Building(erp_id="102", address="Addr 2", org_id=org2.id)
    async_session.add_all([b1, b2])
    await async_session.flush()

    alias1 = BuildingErpAlias(building_id=b1.id, erp_id="102", org_id=test_org.id)
    alias2 = BuildingErpAlias(building_id=b2.id, erp_id="102", org_id=org2.id)
    async_session.add_all([alias1, alias2])
    await async_session.flush()

    # Both should exist
    result = await async_session.execute(
        select(BuildingErpAlias).where(BuildingErpAlias.erp_id == "102")
    )
    assert len(list(result.scalars())) == 2


@pytest.mark.asyncio
async def test_building_per_org_unique(async_session: AsyncSession, test_org):
    """Building.erp_id is now per-org unique (not global)."""
    from src.models.organization import Organization

    org2 = Organization(name="Org B", slug="org-b")
    async_session.add(org2)
    await async_session.flush()

    b1 = Building(erp_id="SAME", address="A1", org_id=test_org.id)
    b2 = Building(erp_id="SAME", address="A2", org_id=org2.id)
    async_session.add_all([b1, b2])
    await async_session.flush()  # Should succeed — different orgs

    assert b1.id != b2.id


# ---------------------------------------------------------------------------
#  Ingestion Pipeline — Alias Creation Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_csv_ingestion_creates_alias(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """CSV ingestion creates an alias for each new building."""
    domus_csv = (
        "Auftragsnummer;Objekt;Einheit;Auftragstext;Handwerkerleistung;Auftragsdatum;Auftragsstatus\n"
        "A-100;BLD-X;W01;Klingelanlage defekt;Elektro;01.02.2024;Neu\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("domus.csv", domus_csv, "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["new_buildings"] == 1

    # Verify alias was created
    result = await async_session.execute(
        select(BuildingErpAlias).where(
            BuildingErpAlias.org_id == test_org.id,
            BuildingErpAlias.erp_id == "BLD-X",
        )
    )
    alias = result.scalar_one_or_none()
    assert alias is not None
    assert alias.erp_system == "domus_4000"

    # Verify building
    bld_result = await async_session.execute(
        select(Building).where(Building.id == alias.building_id)
    )
    building = bld_result.scalar_one()
    assert building.erp_id == "BLD-X"


@pytest.mark.asyncio
async def test_alias_lookup_resolves_to_canonical(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """If an alias already exists for an erp_id, ingestion resolves to the canonical building."""
    # Create canonical building
    building = Building(
        erp_id="CANON-1",
        address="Canonical Addr",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Create alias mapping a different erp_id to the canonical building
    alias = BuildingErpAlias(
        building_id=building.id,
        erp_id="ALIAS-1",
        erp_system="aareon_wodis",
        org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    # Ingest CSV with the alias erp_id
    csv_data = (
        "Meldungsnr;Wirtschaftseinheit;Verwaltungseinheit;Meldungstext;Gewerk;Eingangsdatum;Status\n"
        "M-999;ALIAS-1;VE01;Heizung kaputt;Heizung;15.01.2024;Offen\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("aareon.csv", csv_data, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_buildings"] == 0  # No new building created
    assert data["new_tickets"] == 1

    # Verify ticket points to canonical building
    ticket_result = await async_session.execute(
        select(Ticket).where(Ticket.org_id == test_org.id)
    )
    ticket = ticket_result.scalars().first()
    assert ticket is not None
    assert ticket.building_id == building.id


@pytest.mark.asyncio
async def test_content_hash_uses_original_erp_id(async_session: AsyncSession, test_org):
    """Content hash uses original ERP ID (not canonical) to preserve dedup correctness.

    Uses the pipeline directly to avoid ghost detection timezone issues in SQLite.
    """
    from src.services.ingestion.pipeline import ingest_single_ticket

    # Create building with alias
    building = Building(erp_id="HASH-ORIG", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id, erp_id="HASH-ALIAS", org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    # Ingest via alias erp_id
    t1, dup1 = await ingest_single_ticket(
        session=async_session,
        building_erp_id="HASH-ALIAS",
        description="Heizung kaputt",
        org_id=test_org.id,
    )
    assert not dup1
    assert t1.building_id == building.id

    # Ingest via original erp_id with same description — different hash because
    # content hash uses the raw CSV building_id, not the canonical building id
    t2, dup2 = await ingest_single_ticket(
        session=async_session,
        building_erp_id="HASH-ORIG",
        description="Heizung kaputt",
        org_id=test_org.id,
    )
    assert not dup2  # NOT a duplicate — different building_id in hash
    assert t2.building_id == building.id

    # Both tickets point to the same canonical building
    assert t1.building_id == t2.building_id
    # But they have different content hashes
    assert t1.content_hash != t2.content_hash


@pytest.mark.asyncio
async def test_single_ticket_ingestion_creates_alias(async_session: AsyncSession, test_org):
    """ingest_single_ticket creates an alias for new buildings."""
    from src.services.ingestion.pipeline import ingest_single_ticket

    ticket, is_dup = await ingest_single_ticket(
        session=async_session,
        building_erp_id="SINGLE-BLD",
        description="Wasserschaden im Bad",
        org_id=test_org.id,
        source_system="domus_4000",
    )
    assert not is_dup

    # Verify alias was created
    result = await async_session.execute(
        select(BuildingErpAlias).where(
            BuildingErpAlias.org_id == test_org.id,
            BuildingErpAlias.erp_id == "SINGLE-BLD",
        )
    )
    alias = result.scalar_one_or_none()
    assert alias is not None
    assert alias.erp_system == "domus_4000"


@pytest.mark.asyncio
async def test_single_ticket_alias_lookup(async_session: AsyncSession, test_org):
    """ingest_single_ticket resolves via alias to canonical building."""
    from src.services.ingestion.pipeline import ingest_single_ticket

    # Create building + alias
    building = Building(erp_id="CANON-S", address="Addr S", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id, erp_id="ALIAS-S", org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    ticket, is_dup = await ingest_single_ticket(
        session=async_session,
        building_erp_id="ALIAS-S",
        description="Heizung tropft",
        org_id=test_org.id,
    )
    assert not is_dup
    assert ticket.building_id == building.id


# ---------------------------------------------------------------------------
#  Address-Based Auto-Merge Detection
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_address_merge_detection_during_ingestion(async_session: AsyncSession, test_org):
    """When a new building has the same address as an existing one, it should merge via alias."""
    from src.services.ingestion.pipeline import ingest_single_ticket

    # Create existing building with a real address
    existing = Building(erp_id="ADDR-ORIG", address="Musterstr. 10, 10115 Berlin", org_id=test_org.id)
    async_session.add(existing)
    await async_session.flush()

    # Also create its alias
    alias = BuildingErpAlias(building_id=existing.id, erp_id="ADDR-ORIG", org_id=test_org.id)
    async_session.add(alias)
    await async_session.flush()

    # Ingest ticket with a different erp_id but same address
    ticket, is_dup = await ingest_single_ticket(
        session=async_session,
        building_erp_id="ADDR-NEW",
        description="Fenster klemmt",
        org_id=test_org.id,
        address="Musterstr. 10, 10115 Berlin",
    )
    assert not is_dup
    # Should point to the existing building, not a new one
    assert ticket.building_id == existing.id

    # Verify an alias was created for ADDR-NEW pointing to existing building
    alias_result = await async_session.execute(
        select(BuildingErpAlias).where(
            BuildingErpAlias.org_id == test_org.id,
            BuildingErpAlias.erp_id == "ADDR-NEW",
        )
    )
    new_alias = alias_result.scalar_one_or_none()
    assert new_alias is not None
    assert new_alias.building_id == existing.id


# ---------------------------------------------------------------------------
#  API: Alias CRUD
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_api_list_aliases(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """GET /master-data/aliases lists aliases for a building."""
    building = Building(erp_id="API-BLD", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id, erp_id="API-ALIAS-1", erp_system="domus_4000", org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    resp = await auth_client.get(f"/api/v1/master-data/aliases?building_id={building.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["aliases"]) == 1
    assert data["aliases"][0]["erp_id"] == "API-ALIAS-1"
    assert data["aliases"][0]["erp_system"] == "domus_4000"


@pytest.mark.asyncio
async def test_api_create_alias(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """POST /master-data/aliases creates a new alias."""
    building = Building(erp_id="CREATE-BLD", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/master-data/aliases",
        json={"building_id": str(building.id), "erp_id": "NEW-ALIAS", "erp_system": "aareon_wodis"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["erp_id"] == "NEW-ALIAS"
    assert data["erp_system"] == "aareon_wodis"
    assert data["building_id"] == str(building.id)

    # Verify in DB
    result = await async_session.execute(
        select(BuildingErpAlias).where(BuildingErpAlias.erp_id == "NEW-ALIAS")
    )
    assert result.scalar_one_or_none() is not None


@pytest.mark.asyncio
async def test_api_create_alias_duplicate_rejected(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """POST /master-data/aliases rejects duplicate erp_id in same org."""
    building = Building(erp_id="DUP-BLD", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id, erp_id="TAKEN-ALIAS", org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/master-data/aliases",
        json={"building_id": str(building.id), "erp_id": "TAKEN-ALIAS"},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_api_delete_alias(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """DELETE /master-data/aliases/:id removes an alias."""
    building = Building(erp_id="DEL-BLD", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias = BuildingErpAlias(
        building_id=building.id, erp_id="DEL-ALIAS", org_id=test_org.id,
    )
    async_session.add(alias)
    await async_session.flush()

    resp = await auth_client.delete(f"/api/v1/master-data/aliases/{alias.id}")
    assert resp.status_code == 200

    # Verify gone
    result = await async_session.execute(
        select(BuildingErpAlias).where(BuildingErpAlias.id == alias.id)
    )
    assert result.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
#  API: Building Merge
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_api_merge_buildings(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """POST /master-data/merge moves tickets, aliases, units to canonical."""
    from src.models.unit_master import UnitMaster

    # Create canonical building + alias
    canonical = Building(erp_id="MERGE-CANON", address="Canon Addr", org_id=test_org.id)
    async_session.add(canonical)
    await async_session.flush()
    async_session.add(BuildingErpAlias(building_id=canonical.id, erp_id="MERGE-CANON", org_id=test_org.id))

    # Create duplicate building + alias + ticket + unit
    duplicate = Building(erp_id="MERGE-DUP", address="Dup Addr", org_id=test_org.id)
    async_session.add(duplicate)
    await async_session.flush()
    async_session.add(BuildingErpAlias(building_id=duplicate.id, erp_id="MERGE-DUP", org_id=test_org.id))

    ticket = Ticket(
        building_id=duplicate.id,
        raw_text="Heizung",
        description_clean="heizung",
        category="MEP_HEATING",
        status=TicketStatus.DETECTED,
        ticket_created_at=datetime.utcnow(),
        org_id=test_org.id,
    )
    async_session.add(ticket)

    unit = UnitMaster(
        building_erp_id="MERGE-DUP",
        unit_id="W01",
        org_id=test_org.id,
    )
    async_session.add(unit)
    await async_session.flush()

    # Save IDs before endpoint call — commit() expires all ORM objects
    canonical_id = canonical.id
    duplicate_id = duplicate.id

    resp = await auth_client.post(
        "/api/v1/master-data/merge",
        json={
            "canonical_building_id": str(canonical_id),
            "duplicate_building_id": str(duplicate_id),
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["tickets_moved"] == 1
    assert data["units_moved"] == 1

    # Verify ticket now points to canonical
    await async_session.refresh(ticket)
    assert ticket.building_id == canonical_id

    # Verify unit_master now uses canonical's erp_id
    await async_session.refresh(unit)
    assert unit.building_erp_id == "MERGE-CANON"

    # Verify duplicate building deleted
    dup_check = await async_session.execute(
        select(Building).where(Building.id == duplicate_id)
    )
    assert dup_check.scalar_one_or_none() is None

    # Verify duplicate's erp_id is now an alias of canonical
    alias_check = await async_session.execute(
        select(BuildingErpAlias).where(
            BuildingErpAlias.org_id == test_org.id,
            BuildingErpAlias.erp_id == "MERGE-DUP",
        )
    )
    alias = alias_check.scalar_one_or_none()
    assert alias is not None
    assert alias.building_id == canonical_id


@pytest.mark.asyncio
async def test_api_merge_same_building_rejected(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """POST /master-data/merge rejects merging a building with itself."""
    building = Building(erp_id="SELF-MERGE", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/master-data/merge",
        json={
            "canonical_building_id": str(building.id),
            "duplicate_building_id": str(building.id),
        },
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
#  Portfolio listing includes aliases
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_portfolio_includes_aliases(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """GET /master-data/portfolio returns erp_aliases per building."""
    building = Building(erp_id="PORT-BLD", address="Addr", org_id=test_org.id)
    async_session.add(building)
    await async_session.flush()

    alias1 = BuildingErpAlias(building_id=building.id, erp_id="PORT-BLD", erp_system="domus_4000", org_id=test_org.id)
    alias2 = BuildingErpAlias(building_id=building.id, erp_id="PORT-ALIAS", erp_system="aareon_wodis", org_id=test_org.id)
    async_session.add_all([alias1, alias2])
    await async_session.flush()

    resp = await auth_client.get("/api/v1/master-data/portfolio")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) >= 1

    # Find our building
    bld = next((b for b in data["items"] if b["erp_id"] == "PORT-BLD"), None)
    assert bld is not None
    assert len(bld["erp_aliases"]) == 2
    alias_erp_ids = {a["erp_id"] for a in bld["erp_aliases"]}
    assert alias_erp_ids == {"PORT-BLD", "PORT-ALIAS"}


# ---------------------------------------------------------------------------
#  Sync Portfolio
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_portfolio_creates_unit_master(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """POST /master-data/sync-portfolio creates unit_master entries from ticket data."""
    # Create a building with a real address
    building = Building(
        erp_id="SYNC-BLD",
        address="Musterstr. 1, 10115 Berlin",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Create tickets with unit_ids for this building
    for unit_id in ["WE01", "WE02"]:
        ticket = Ticket(
            building_id=building.id,
            raw_text="Test ticket",
            description_clean="Test ticket",
            category="MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            unit_id=unit_id,
            content_hash=str(uuid.uuid4()),
            ticket_created_at=datetime.utcnow(),
            org_id=test_org.id,
        )
        async_session.add(ticket)
    await async_session.flush()

    # No unit_master entries yet
    check = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.building_erp_id == "SYNC-BLD",
        )
    )
    assert len(list(check.scalars())) == 0

    # Sync
    resp = await auth_client.post("/api/v1/master-data/sync-portfolio")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["buildings_synced"] >= 1
    assert data["units_created"] >= 2

    # Verify unit_master entries were created
    check2 = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.building_erp_id == "SYNC-BLD",
        )
    )
    entries = list(check2.scalars())
    assert len(entries) == 2
    unit_ids = {e.unit_id for e in entries}
    assert unit_ids == {"WE01", "WE02"}
    # Address should be parsed from building
    for e in entries:
        assert e.street_address == "Musterstr. 1"
        assert e.zip_code == "10115"
        assert e.city == "Berlin"


@pytest.mark.asyncio
async def test_sync_portfolio_skips_existing(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """Sync does not duplicate entries that already exist in unit_master."""
    building = Building(
        erp_id="SYNC-EXIST",
        address="Addr",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Pre-existing unit_master entry
    existing = UnitMaster(
        building_erp_id="SYNC-EXIST",
        unit_id="SYNC-EXIST",
        org_id=test_org.id,
    )
    async_session.add(existing)
    await async_session.flush()

    resp = await auth_client.post("/api/v1/master-data/sync-portfolio")
    assert resp.status_code == 200
    data = resp.json()
    # Building already has master data, should not be touched
    # (other buildings without data may get synced, but this one shouldn't add more)

    check = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.building_erp_id == "SYNC-EXIST",
        )
    )
    entries = list(check.scalars())
    assert len(entries) == 1  # still just the one pre-existing


@pytest.mark.asyncio
async def test_ingestion_auto_creates_unit_master(auth_client: AsyncClient, test_org, async_session: AsyncSession):
    """CSV ingestion auto-creates unit_master when ticket has unit_id."""
    domus_csv = (
        "Auftragsnummer;Objekt;Einheit;Auftragstext;Handwerkerleistung;Auftragsdatum;Auftragsstatus\n"
        "A-UM1;AUTO-UM-BLD;WE99;Heizung defekt;Heizung;01.02.2024;Neu\n"
    ).encode("utf-8")

    resp = await auth_client.post(
        "/api/v1/ingest/csv",
        files={"file": ("domus.csv", domus_csv, "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["new_tickets"] == 1

    # Verify unit_master auto-created
    check = await async_session.execute(
        select(UnitMaster).where(
            UnitMaster.org_id == test_org.id,
            UnitMaster.building_erp_id == "AUTO-UM-BLD",
            UnitMaster.unit_id == "WE99",
        )
    )
    um = check.scalar_one_or_none()
    assert um is not None
