"""Tests for vendor appeal CRUD and review workflow."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor


@pytest_asyncio.fixture
async def appeal_data(async_session: AsyncSession, test_org, test_user):
    """Seed data for appeal tests."""
    org_id = test_org.id

    building = Building(
        erp_id="APPEAL-001",
        address="Appeal Str. 1, 10115 Berlin",
        risk_score=50.0,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    vendor_blocked = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c01"),
        name="Blocked Vendor for Appeal",
        contact_email="blocked@vendor.de",
        vendor_status="blocked",
        blocked_categories=["LEGAL_MOLD"],
        status_reason="Too many ghost tickets",
        status_changed_at=datetime.utcnow(),
        status_changed_by=test_user.id,
        org_id=org_id,
    )
    vendor_active = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c02"),
        name="Active Vendor No Appeal",
        org_id=org_id,
    )
    async_session.add_all([vendor_blocked, vendor_active])
    await async_session.flush()

    # Need some tickets for the vendor
    for i in range(5):
        async_session.add(Ticket(
            building_id=building.id,
            raw_text=f"ticket {i}",
            description_clean=f"ticket {i}",
            category="LEGAL_MOLD",
            status=TicketStatus.DETECTED,
            is_ghost=True,
            vendor_id=vendor_blocked.id,
            ticket_created_at=datetime.utcnow(),
            org_id=org_id,
        ))
    await async_session.flush()

    return {
        "vendor_blocked": vendor_blocked,
        "vendor_active": vendor_active,
    }


@pytest.mark.asyncio
async def test_create_appeal_for_blocked_vendor(auth_client, appeal_data):
    """PM can file an appeal for a blocked vendor."""
    vendor = appeal_data["vendor_blocked"]
    resp = await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Vendor has improved their processes"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["vendor_id"] == str(vendor.id)
    assert data["appeal_reason"] == "Vendor has improved their processes"
    assert data["status"] == "pending"
    # Leakage fields should be populated (vendor has 5 ghost tickets)
    assert data["estimated_leakage"] is not None
    assert data["estimated_leakage"] > 0
    assert data["leakage_details"] is not None
    assert data["leakage_details"]["ghost_count"] == 5


@pytest.mark.asyncio
async def test_create_appeal_for_active_vendor_fails(auth_client, appeal_data):
    """Cannot file an appeal for an active vendor."""
    vendor = appeal_data["vendor_active"]
    resp = await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "This should fail"},
    )
    assert resp.status_code == 400
    assert "probation or blocked" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_list_vendor_appeals(auth_client, appeal_data):
    """Can list appeals for a vendor."""
    vendor = appeal_data["vendor_blocked"]

    # Create two appeals
    await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "First appeal"},
    )
    await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Second appeal"},
    )

    resp = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor.id}/appeals")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["appeals"]) == 2


@pytest.mark.asyncio
async def test_approve_appeal_restores_vendor(auth_client, appeal_data, async_session):
    """Approving an appeal restores vendor to active."""
    vendor = appeal_data["vendor_blocked"]

    # Create appeal
    resp = await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Vendor reformed"},
    )
    appeal_id = resp.json()["id"]

    # Approve it
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/appeals/{appeal_id}/review",
        json={"decision": "approved", "notes": "Verified improvement"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "approved"
    assert data["reviewer_notes"] == "Verified improvement"

    # Verify vendor is now active
    await async_session.refresh(vendor)
    assert vendor.vendor_status == "active"
    assert vendor.blocked_categories is None


@pytest.mark.asyncio
async def test_reject_appeal_keeps_vendor_status(auth_client, appeal_data, async_session):
    """Rejecting an appeal doesn't change vendor status."""
    vendor = appeal_data["vendor_blocked"]

    resp = await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Please reconsider"},
    )
    appeal_id = resp.json()["id"]

    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/appeals/{appeal_id}/review",
        json={"decision": "rejected", "notes": "Still below threshold"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"

    # Vendor should still be blocked
    await async_session.refresh(vendor)
    assert vendor.vendor_status == "blocked"


@pytest.mark.asyncio
async def test_review_already_reviewed_appeal_fails(auth_client, appeal_data):
    """Cannot review an already-reviewed appeal."""
    vendor = appeal_data["vendor_blocked"]

    resp = await auth_client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Appeal"},
    )
    appeal_id = resp.json()["id"]

    # First review
    await auth_client.patch(
        f"/api/v1/dashboard/vendors/appeals/{appeal_id}/review",
        json={"decision": "rejected"},
    )

    # Second review should fail
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/appeals/{appeal_id}/review",
        json={"decision": "approved"},
    )
    assert resp.status_code == 400
    assert "already been" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_viewer_cannot_create_appeal(make_auth_client, appeal_data, viewer_user):
    """Viewer users cannot file appeals."""
    client = await make_auth_client(viewer_user)
    vendor = appeal_data["vendor_blocked"]
    resp = await client.post(
        f"/api/v1/dashboard/vendors/{vendor.id}/appeals",
        json={"reason": "Should fail"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_nonexistent_appeal_returns_404(auth_client, appeal_data):
    """Reviewing a non-existent appeal returns 404."""
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/appeals/{uuid.uuid4()}/review",
        json={"decision": "approved"},
    )
    assert resp.status_code == 404
