"""Tests for dashboard API endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor

NOW = datetime.utcnow()


def days_ago(n: int) -> datetime:
    return NOW - timedelta(days=n)


@pytest_asyncio.fixture
async def seeded_session(async_session: AsyncSession):
    """Seed the test DB with dashboard test data."""
    # Create vendors (no specializations — ARRAY not supported in SQLite)
    vendor_mold = Vendor(
        id=uuid.uuid4(),
        name="SchimmelEx Sanierung",
        contact_email="einsatz@schimmelex.de",
    )
    vendor_plumbing = Vendor(
        id=uuid.uuid4(),
        name="Rohrfrei GmbH",
        contact_email="service@rohrfrei.de",
    )
    async_session.add_all([vendor_mold, vendor_plumbing])
    await async_session.flush()

    # Create buildings
    building1 = Building(
        erp_id="TEST-001",
        address="Teststraße 1, 10115 Berlin",
        risk_score=75.0,
        latitude=52.52,
        longitude=13.405,
    )
    building2 = Building(
        erp_id="TEST-002",
        address="Teststraße 2, 10115 Berlin",
        risk_score=30.0,
        latitude=52.51,
        longitude=13.41,
    )
    async_session.add_all([building1, building2])
    await async_session.flush()

    # Create tickets for building1
    ticket_mold1 = Ticket(
        building_id=building1.id,
        raw_text="Schimmel im Bad",
        description_clean="Schimmel im Bad",
        category="LEGAL_MOLD",
        status=TicketStatus.ASSIGNED,
        is_ghost=True,
        human_flagged=True,
        vendor_id=vendor_mold.id,
        ticket_created_at=days_ago(5),
    )
    ticket_mold2 = Ticket(
        building_id=building1.id,
        raw_text="Schimmel an Decke",
        description_clean="Schimmel an Decke",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        is_ghost=True,
        vendor_id=vendor_mold.id,
        ticket_created_at=days_ago(30),
    )
    ticket_heating = Ticket(
        building_id=building1.id,
        raw_text="Heizung defekt",
        description_clean="Heizung defekt",
        category="MEP_HEATING",
        status=TicketStatus.RESOLVED,
        vendor_id=vendor_plumbing.id,
        ticket_created_at=days_ago(20),
    )
    # Ticket for building2
    ticket_plumbing = Ticket(
        building_id=building2.id,
        raw_text="Rohrbruch",
        description_clean="Rohrbruch im Bad",
        category="MEP_PLUMBING",
        status=TicketStatus.ASSIGNED,
        is_ghost=True,
        vendor_id=vendor_plumbing.id,
        ticket_created_at=days_ago(3),
    )
    async_session.add_all([ticket_mold1, ticket_mold2, ticket_heating, ticket_plumbing])
    await async_session.flush()

    # Create inspection with moisture reading for ticket_mold1
    # Note: photo_urls uses ARRAY(String) which isn't supported in SQLite,
    # so we test evidence completeness via has_inspection + has_moisture_reading only
    inspection_mold = Inspection(
        ticket_id=ticket_mold1.id,
        inspector_id=uuid.uuid4(),
        notes="Feuchtigkeitsmessung durchgeführt",
        metadata_={"moisture_level": "critical", "severity": "high"},
    )
    # Inspection without moisture for ticket_mold2 (no moisture reading, no photos)
    inspection_mold2 = Inspection(
        ticket_id=ticket_mold2.id,
        inspector_id=uuid.uuid4(),
        notes="Sichtprüfung durchgeführt",
        metadata_={"severity": "medium"},
    )
    async_session.add_all([inspection_mold, inspection_mold2])
    await async_session.commit()

    return {
        "building1": building1,
        "building2": building2,
        "vendor_mold": vendor_mold,
        "vendor_plumbing": vendor_plumbing,
        "ticket_mold1": ticket_mold1,
        "ticket_mold2": ticket_mold2,
        "ticket_heating": ticket_heating,
        "ticket_plumbing": ticket_plumbing,
    }


class TestDashboardSummary:
    """Tests for GET /api/v1/dashboard/summary."""

    @pytest.mark.asyncio
    async def test_summary_returns_kpis(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200
        data = response.json()

        assert data["total_buildings"] == 2
        assert data["total_tickets"] == 4
        # 3 open (mold1 assigned, mold2 detected, plumbing assigned); heating is resolved
        assert data["open_tickets"] == 3
        assert data["ghost_tickets"] == 3  # mold1, mold2, plumbing

    @pytest.mark.asyncio
    async def test_summary_status_breakdown(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/summary")
        data = response.json()
        status = data["tickets_by_status"]

        assert status["detected"] == 1
        assert status["assigned"] == 2
        assert status["resolved"] == 1

    @pytest.mark.asyncio
    async def test_summary_category_breakdown(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/summary")
        data = response.json()
        categories = {c["category"]: c["count"] for c in data["tickets_by_category"]}

        assert categories["LEGAL_MOLD"] == 2
        assert categories["MEP_HEATING"] == 1
        assert categories["MEP_PLUMBING"] == 1

    @pytest.mark.asyncio
    async def test_summary_risk_metrics(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/summary")
        data = response.json()

        assert data["avg_risk_score"] == 52.5  # (75 + 30) / 2
        assert data["high_risk_building_count"] == 1  # only building1 > 60


class TestDashboardMap:
    """Tests for GET /api/v1/dashboard/map."""

    @pytest.mark.asyncio
    async def test_map_returns_buildings_with_coords(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/map")
        assert response.status_code == 200
        data = response.json()

        assert len(data["buildings"]) == 2
        b1 = next(b for b in data["buildings"] if b["erp_id"] == "TEST-001")
        assert b1["latitude"] == 52.52
        assert b1["longitude"] == 13.405
        assert b1["risk_score"] == 75.0

    @pytest.mark.asyncio
    async def test_map_ticket_counts(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/map")
        data = response.json()

        b1 = next(b for b in data["buildings"] if b["erp_id"] == "TEST-001")
        # building1 has 2 open tickets (mold1, mold2), heating is resolved
        assert b1["open_ticket_count"] == 2
        assert b1["ghost_ticket_count"] == 2


class TestLiabilityShield:
    """Tests for GET /api/v1/dashboard/liability-shield."""

    @pytest.mark.asyncio
    async def test_liability_returns_mold_cases(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/liability-shield")
        assert response.status_code == 200
        data = response.json()

        assert data["total_cases"] == 2  # 2 LEGAL_MOLD tickets

    @pytest.mark.asyncio
    async def test_liability_evidence_completeness(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/liability-shield")
        data = response.json()

        # Find ticket_mold1 case (has inspection + moisture, no photos in SQLite)
        case1 = next(c for c in data["cases"] if c["description"] == "Schimmel im Bad")
        assert case1["has_inspection"] is True
        assert case1["has_moisture_reading"] is True
        # photos can't be tested with SQLite (ARRAY not supported at runtime)
        assert case1["evidence_completion_pct"] == pytest.approx(66.7, abs=0.1)

        # Find ticket_mold2 case (has inspection, no moisture, no photos)
        case2 = next(c for c in data["cases"] if c["description"] == "Schimmel an Decke")
        assert case2["has_inspection"] is True
        assert case2["has_moisture_reading"] is False
        assert case2["has_photos"] is False
        assert case2["evidence_completion_pct"] == pytest.approx(33.3, abs=0.1)


class TestVendorAccountability:
    """Tests for GET /api/v1/dashboard/vendor-accountability."""

    @pytest.mark.asyncio
    async def test_vendor_accountability_returns_stats(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/vendor-accountability")
        assert response.status_code == 200
        data = response.json()

        assert len(data["vendors"]) == 2

    @pytest.mark.asyncio
    async def test_vendor_ghost_rates(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        mold_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "SchimmelEx Sanierung")
        assert mold_vendor["total_tickets"] == 2
        assert mold_vendor["ghost_count"] == 2
        assert mold_vendor["ghost_rate_pct"] == 100.0

        plumbing_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "Rohrfrei GmbH")
        assert plumbing_vendor["total_tickets"] == 2
        assert plumbing_vendor["ghost_count"] == 1
        assert plumbing_vendor["ghost_rate_pct"] == 50.0

    @pytest.mark.asyncio
    async def test_vendor_sorted_by_ghost_rate_desc(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        # SchimmelEx (100%) should be first, Rohrfrei (50%) second
        assert data["vendors"][0]["vendor_name"] == "SchimmelEx Sanierung"
        assert data["vendors"][1]["vendor_name"] == "Rohrfrei GmbH"


class TestVendorCRUD:
    """Tests for vendor CRUD endpoints."""

    @pytest.mark.asyncio
    async def test_list_vendors(self, client, seeded_session):
        response = await client.get("/api/v1/dashboard/vendors")
        assert response.status_code == 200
        data = response.json()

        assert len(data["vendors"]) == 2

    @pytest.mark.asyncio
    async def test_create_vendor(self, client, seeded_session):
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={
                "name": "Neuer Handwerker GmbH",
                "contact_email": "info@neuer.de",
                "phone": "+49 30 1234567",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Neuer Handwerker GmbH"
        assert data["contact_email"] == "info@neuer.de"

    @pytest.mark.asyncio
    async def test_create_duplicate_vendor_fails(self, client, seeded_session):
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "SchimmelEx Sanierung"},
        )
        assert response.status_code == 409


class TestDashboardEmpty:
    """Tests for dashboard endpoints with empty database."""

    @pytest.mark.asyncio
    async def test_summary_empty(self, client):
        response = await client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["total_buildings"] == 0
        assert data["total_tickets"] == 0

    @pytest.mark.asyncio
    async def test_map_empty(self, client):
        response = await client.get("/api/v1/dashboard/map")
        assert response.status_code == 200
        assert response.json()["buildings"] == []

    @pytest.mark.asyncio
    async def test_liability_empty(self, client):
        response = await client.get("/api/v1/dashboard/liability-shield")
        assert response.status_code == 200
        data = response.json()
        assert data["total_cases"] == 0
        assert data["avg_evidence_completion"] == 0.0

    @pytest.mark.asyncio
    async def test_vendor_accountability_empty(self, client):
        response = await client.get("/api/v1/dashboard/vendor-accountability")
        assert response.status_code == 200
        assert response.json()["vendors"] == []
