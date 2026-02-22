"""Tests for vendor assignment endpoint (PATCH /tickets/{id}/vendor)."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor


@pytest_asyncio.fixture
async def assignment_data(async_session: AsyncSession, test_org, test_user):
    """Seed data for vendor assignment tests."""
    org_id = test_org.id

    building = Building(
        erp_id="ASSIGN-001",
        address="Assignment Str. 1, 10115 Berlin",
        risk_score=50.0,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    vendor_active = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b01"),
        name="Active Vendor GmbH",
        contact_email="active@vendor.de",
        org_id=org_id,
    )
    vendor_blocked = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b02"),
        name="Blocked Vendor GmbH",
        contact_email="blocked@vendor.de",
        vendor_status="blocked",
        blocked_categories=["LEGAL_MOLD"],
        org_id=org_id,
    )
    async_session.add_all([vendor_active, vendor_blocked])
    await async_session.flush()

    ticket = Ticket(
        building_id=building.id,
        raw_text="Test ticket for assignment",
        description_clean="Test ticket for assignment",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        is_ghost=False,
        ticket_created_at=datetime.utcnow(),
        org_id=org_id,
    )
    async_session.add(ticket)
    await async_session.flush()

    return {
        "building": building,
        "vendor_active": vendor_active,
        "vendor_blocked": vendor_blocked,
        "ticket": ticket,
    }


@pytest.mark.asyncio
async def test_assign_vendor_to_ticket(auth_client, assignment_data):
    """PM can assign a vendor to a ticket."""
    ticket = assignment_data["ticket"]
    vendor = assignment_data["vendor_active"]
    resp = await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(vendor.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ticket_id"] == str(ticket.id)
    assert data["vendor_id"] == str(vendor.id)
    assert data["vendor_name"] == "Active Vendor GmbH"
    assert data["warning"] is None


@pytest.mark.asyncio
async def test_unassign_vendor_from_ticket(auth_client, assignment_data):
    """PM can unassign a vendor from a ticket."""
    ticket = assignment_data["ticket"]
    vendor = assignment_data["vendor_active"]

    # First assign
    await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(vendor.id)},
    )

    # Then unassign
    resp = await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": None},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_id"] is None
    assert data["vendor_name"] is None


@pytest.mark.asyncio
async def test_assign_blocked_vendor_returns_warning(auth_client, assignment_data):
    """Assigning a blocked vendor returns a warning but succeeds."""
    ticket = assignment_data["ticket"]
    vendor = assignment_data["vendor_blocked"]
    resp = await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(vendor.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_id"] == str(vendor.id)
    assert data["warning"] is not None
    assert "blocked" in data["warning"].lower()


@pytest.mark.asyncio
async def test_assign_nonexistent_vendor_returns_404(auth_client, assignment_data):
    """Assigning a non-existent vendor returns 404."""
    ticket = assignment_data["ticket"]
    resp = await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(uuid.uuid4())},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_assign_vendor_to_nonexistent_ticket_returns_404(auth_client, assignment_data):
    """Assigning a vendor to a non-existent ticket returns 404."""
    vendor = assignment_data["vendor_active"]
    resp = await auth_client.patch(
        f"/api/v1/tickets/{uuid.uuid4()}/vendor",
        json={"vendor_id": str(vendor.id)},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_assign_vendor_viewer_forbidden(make_auth_client, assignment_data, viewer_user):
    """Viewer users cannot assign vendors."""
    client = await make_auth_client(viewer_user)
    ticket = assignment_data["ticket"]
    vendor = assignment_data["vendor_active"]
    resp = await client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(vendor.id)},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_assign_vendor_creates_audit_log(auth_client, assignment_data, async_session):
    """Assigning a vendor creates an audit log entry."""
    from sqlalchemy import select
    from src.models.audit_log import AuditLog

    ticket = assignment_data["ticket"]
    vendor = assignment_data["vendor_active"]

    await auth_client.patch(
        f"/api/v1/tickets/{ticket.id}/vendor",
        json={"vendor_id": str(vendor.id)},
    )

    result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.ticket_id == ticket.id,
            AuditLog.action == "vendor_assigned",
        )
    )
    log = result.scalar_one_or_none()
    assert log is not None
    assert log.details["vendor_name"] == "Active Vendor GmbH"
