"""Tests for bulk operations endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor


@pytest_asyncio.fixture
async def bulk_data(async_session: AsyncSession, test_org):
    """Create buildings, tickets, and vendors for bulk testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b10"),
        erp_id="B-BULK-001",
        address="Bulk Test St 1",
        org_id=test_org.id,
    )
    async_session.add(building)

    vendor = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d10"),
        name="Bulk Vendor",
        org_id=test_org.id,
    )
    blocked_vendor = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d11"),
        name="Blocked Vendor",
        org_id=test_org.id,
        vendor_status="blocked",
    )
    async_session.add(vendor)
    async_session.add(blocked_vendor)
    await async_session.flush()

    now = datetime.utcnow()
    tickets = []
    for i in range(5):
        t = Ticket(
            id=uuid.UUID(f"00000000-0000-4000-a000-0000000000{i+10:02x}"),
            building_id=building.id,
            raw_text=f"Bulk ticket {i}",
            description_clean=f"Bulk ticket {i}",
            category="LEGAL_MOLD" if i < 3 else "MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            ticket_created_at=now - timedelta(days=i),
            org_id=test_org.id,
        )
        async_session.add(t)
        tickets.append(t)

    await async_session.flush()
    return {
        "building": building,
        "tickets": tickets,
        "vendor": vendor,
        "blocked_vendor": blocked_vendor,
    }


@pytest.mark.asyncio
async def test_bulk_status_update(auth_client: AsyncClient, bulk_data):
    ticket_ids = [str(t.id) for t in bulk_data["tickets"][:3]]
    resp = await auth_client.post(
        "/api/v1/tickets/bulk/status",
        json={"ticket_ids": ticket_ids, "status": "assigned"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["updated_count"] == 3
    assert data["errors"] == []


@pytest.mark.asyncio
async def test_bulk_status_partial_failure(auth_client: AsyncClient, bulk_data):
    real_id = str(bulk_data["tickets"][0].id)
    fake_id = str(uuid.uuid4())
    resp = await auth_client.post(
        "/api/v1/tickets/bulk/status",
        json={"ticket_ids": [real_id, fake_id], "status": "assigned"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["updated_count"] == 1
    assert len(data["errors"]) == 1


@pytest.mark.asyncio
async def test_bulk_status_max_limit(auth_client: AsyncClient, bulk_data):
    # 101 IDs should fail validation
    ids = [str(uuid.uuid4()) for _ in range(101)]
    resp = await auth_client.post(
        "/api/v1/tickets/bulk/status",
        json={"ticket_ids": ids, "status": "assigned"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_bulk_vendor_reassign(auth_client: AsyncClient, bulk_data):
    ticket_ids = [str(t.id) for t in bulk_data["tickets"][:2]]
    vendor_id = str(bulk_data["vendor"].id)
    resp = await auth_client.post(
        "/api/v1/tickets/bulk/vendor",
        json={"ticket_ids": ticket_ids, "vendor_id": vendor_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["updated_count"] == 2
    assert data["warnings"] == []


@pytest.mark.asyncio
async def test_bulk_vendor_blocked_warning(auth_client: AsyncClient, bulk_data):
    ticket_ids = [str(t.id) for t in bulk_data["tickets"][:2]]
    blocked_id = str(bulk_data["blocked_vendor"].id)
    resp = await auth_client.post(
        "/api/v1/tickets/bulk/vendor",
        json={"ticket_ids": ticket_ids, "vendor_id": blocked_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["updated_count"] == 2
    assert len(data["warnings"]) > 0


@pytest.mark.asyncio
async def test_csv_export(auth_client: AsyncClient, bulk_data):
    resp = await auth_client.get("/api/v1/tickets/export")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    lines = resp.text.strip().split("\n")
    assert len(lines) == 6  # header + 5 tickets
    assert "id" in lines[0]


@pytest.mark.asyncio
async def test_csv_export_with_filter(auth_client: AsyncClient, bulk_data):
    resp = await auth_client.get("/api/v1/tickets/export?category=LEGAL_MOLD")
    assert resp.status_code == 200
    lines = resp.text.strip().split("\n")
    assert len(lines) == 4  # header + 3 LEGAL_MOLD tickets


@pytest.mark.asyncio
async def test_bulk_viewer_forbidden(
    async_session: AsyncSession, test_org, viewer_user, make_auth_client, bulk_data
):
    client = await make_auth_client(viewer_user)
    resp = await client.post(
        "/api/v1/tickets/bulk/status",
        json={"ticket_ids": [str(bulk_data["tickets"][0].id)], "status": "assigned"},
    )
    assert resp.status_code == 403
