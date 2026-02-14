"""Tests for ticket evidence detail endpoints."""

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
async def evidence_session(async_session: AsyncSession, test_org):
    """Seed the test DB with evidence-specific data."""
    org_id = test_org.id

    vendor = Vendor(
        id=uuid.uuid4(),
        name="TestVendor GmbH",
        contact_email="test@vendor.de",
        phone="+49 30 9999999",
        org_id=org_id,
    )
    async_session.add(vendor)
    await async_session.flush()

    building = Building(
        erp_id="EV-001",
        address="Evidenzstraße 1, 10115 Berlin",
        risk_score=70.0,
        latitude=52.52,
        longitude=13.405,
        floor_count=5,
        units_per_floor=4,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    # Ghost ticket with related IDs
    related_ticket = Ticket(
        id=uuid.uuid4(),
        building_id=building.id,
        raw_text="Schimmel im Keller",
        description_clean="Schimmel im Keller",
        category="LEGAL_MOLD",
        status=TicketStatus.RESOLVED,
        is_ghost=False,
        vendor_id=vendor.id,
        ticket_created_at=days_ago(60),
        org_id=org_id,
    )
    async_session.add(related_ticket)
    await async_session.flush()

    ghost_ticket = Ticket(
        id=uuid.uuid4(),
        building_id=building.id,
        raw_text="Schimmel im Bad erneut",
        description_clean="Schimmel im Bad erneut",
        category="LEGAL_MOLD",
        status=TicketStatus.ASSIGNED,
        is_ghost=True,
        ghost_related_ids=[str(related_ticket.id)],
        human_flagged=True,
        vendor_id=vendor.id,
        unit_id="WE03",
        ticket_created_at=days_ago(5),
        org_id=org_id,
    )
    async_session.add(ghost_ticket)
    await async_session.flush()

    # Non-ghost ticket
    normal_ticket = Ticket(
        id=uuid.uuid4(),
        building_id=building.id,
        raw_text="Heizung defekt",
        description_clean="Heizung defekt",
        category="MEP_HEATING",
        status=TicketStatus.DETECTED,
        is_ghost=False,
        ticket_created_at=days_ago(2),
        org_id=org_id,
    )
    async_session.add(normal_ticket)
    await async_session.flush()

    # Inspection with moisture + tenant statement for ghost ticket
    insp_with_moisture = Inspection(
        ticket_id=ghost_ticket.id,
        inspector_id=uuid.uuid4(),
        notes="Mieter berichtet Schimmelbildung seit 3 Monaten",
        metadata_={"moisture_level": "critical", "severity": "high", "area_sqm": 4.5},
        org_id=org_id,
    )
    # Inspection for related ticket
    insp_related = Inspection(
        ticket_id=related_ticket.id,
        inspector_id=uuid.uuid4(),
        notes="Sichtprüfung Keller",
        metadata_={"severity": "medium"},
        org_id=org_id,
    )
    async_session.add_all([insp_with_moisture, insp_related])
    await async_session.commit()

    return {
        "building": building,
        "vendor": vendor,
        "ghost_ticket": ghost_ticket,
        "related_ticket": related_ticket,
        "normal_ticket": normal_ticket,
    }


class TestTicketEvidence:
    """Tests for GET /api/v1/dashboard/tickets/{id}/evidence."""

    @pytest.mark.asyncio
    async def test_evidence_returns_ticket_data(self, auth_client, evidence_session):
        tid = str(evidence_session["ghost_ticket"].id)
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{tid}/evidence")
        assert response.status_code == 200
        data = response.json()

        assert data["ticket_id"] == tid
        assert data["category"] == "LEGAL_MOLD"
        assert data["status"] == "assigned"
        assert data["building_address"] == "Evidenzstraße 1, 10115 Berlin"
        assert data["building_erp_id"] == "EV-001"
        assert data["floor_count"] == 5
        assert data["units_per_floor"] == 4

    @pytest.mark.asyncio
    async def test_evidence_includes_inspections(self, auth_client, evidence_session):
        tid = str(evidence_session["ghost_ticket"].id)
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{tid}/evidence")
        data = response.json()

        assert len(data["inspections"]) == 1
        insp = data["inspections"][0]
        assert "moisture_level" in insp["metadata_"]
        assert "Mieter" in insp["notes"]

    @pytest.mark.asyncio
    async def test_evidence_readiness_computed(self, auth_client, evidence_session):
        tid = str(evidence_session["ghost_ticket"].id)
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{tid}/evidence")
        data = response.json()

        r = data["evidence_readiness"]
        assert r["has_inspection"] is True
        assert r["has_moisture_reading"] is True
        # photos not available in SQLite test
        assert r["has_photos"] is False
        assert r["has_tenant_statement"] is True  # "Mieter" keyword
        assert r["completion_pct"] == 75.0
        assert r["level"] == "green"

    @pytest.mark.asyncio
    async def test_evidence_404_missing_ticket(self, auth_client, evidence_session):
        fake_id = str(uuid.uuid4())
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{fake_id}/evidence")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_ghost_timeline_populated(self, auth_client, evidence_session):
        tid = str(evidence_session["ghost_ticket"].id)
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{tid}/evidence")
        data = response.json()

        # Related ticket + current ticket = 2 entries
        assert len(data["ghost_timeline"]) == 2
        # First entry is the related ticket (earlier)
        assert data["ghost_timeline"][0]["description"] == "Schimmel im Keller"
        # Last entry is current ticket
        assert data["ghost_timeline"][1]["ticket_id"] == tid

    @pytest.mark.asyncio
    async def test_non_ghost_empty_timeline(self, auth_client, evidence_session):
        tid = str(evidence_session["normal_ticket"].id)
        response = await auth_client.get(f"/api/v1/dashboard/tickets/{tid}/evidence")
        data = response.json()

        assert data["ghost_timeline"] == []
        assert data["is_ghost"] is False


class TestTicketReport:
    """Tests for POST /api/v1/dashboard/tickets/{id}/report."""

    @pytest.mark.asyncio
    async def test_report_returns_pdf(self, auth_client, evidence_session):
        tid = str(evidence_session["ghost_ticket"].id)
        response = await auth_client.post(f"/api/v1/dashboard/tickets/{tid}/report")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        # PDF starts with %PDF
        assert response.content[:5] == b"%PDF-"

    @pytest.mark.asyncio
    async def test_report_404_missing_ticket(self, auth_client, evidence_session):
        fake_id = str(uuid.uuid4())
        response = await auth_client.post(f"/api/v1/dashboard/tickets/{fake_id}/report")
        assert response.status_code == 404
