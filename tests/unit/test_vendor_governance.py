"""Tests for vendor governance: status management, sentinel, settings."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor

NOW = datetime.utcnow()


def days_ago(n: int) -> datetime:
    return NOW - timedelta(days=n)


@pytest_asyncio.fixture
async def gov_session(async_session: AsyncSession, test_org, test_user):
    """Seed DB with vendors and tickets for governance testing."""
    org_id = test_org.id

    building = Building(
        erp_id="GOV-001",
        address="Governance Str. 1, 10115 Berlin",
        risk_score=50.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    # Vendor with high ghost rate (should trigger sentinel)
    vendor_bad = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000a01"),
        name="Bad Vendor GmbH",
        contact_email="bad@vendor.de",
        org_id=org_id,
    )
    # Vendor with low ghost rate (healthy)
    vendor_good = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000a02"),
        name="Good Vendor GmbH",
        contact_email="good@vendor.de",
        org_id=org_id,
    )
    # Vendor with too few tickets (below threshold)
    vendor_small = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000a03"),
        name="Small Vendor GmbH",
        org_id=org_id,
    )
    async_session.add_all([vendor_bad, vendor_good, vendor_small])
    await async_session.flush()

    # Bad vendor: 12 tickets, 8 ghost (66.7% ghost rate -> above block threshold)
    for i in range(12):
        t = Ticket(
            building_id=building.id,
            raw_text=f"Bad ticket {i}",
            description_clean=f"Bad ticket {i}",
            category="LEGAL_MOLD" if i < 6 else "MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            is_ghost=i < 8,
            vendor_id=vendor_bad.id,
            ticket_created_at=days_ago(i + 1),
            org_id=org_id,
        )
        async_session.add(t)

    # Good vendor: 15 tickets, 1 ghost (6.7% ghost rate -> healthy)
    for i in range(15):
        t = Ticket(
            building_id=building.id,
            raw_text=f"Good ticket {i}",
            description_clean=f"Good ticket {i}",
            category="MEP_HEATING",
            status=TicketStatus.RESOLVED if i > 5 else TicketStatus.ASSIGNED,
            is_ghost=i == 0,
            vendor_id=vendor_good.id,
            ticket_created_at=days_ago(i + 1),
            org_id=org_id,
        )
        async_session.add(t)

    # Small vendor: 3 tickets (below min_tickets_for_action=10)
    for i in range(3):
        t = Ticket(
            building_id=building.id,
            raw_text=f"Small ticket {i}",
            description_clean=f"Small ticket {i}",
            category="MEP_ELECTRIC",
            status=TicketStatus.DETECTED,
            is_ghost=True,
            vendor_id=vendor_small.id,
            ticket_created_at=days_ago(i + 1),
            org_id=org_id,
        )
        async_session.add(t)

    await async_session.flush()

    return {
        "building": building,
        "vendor_bad": vendor_bad,
        "vendor_good": vendor_good,
        "vendor_small": vendor_small,
    }


# =============================================================================
# Vendor Status Update
# =============================================================================


@pytest.mark.asyncio
async def test_update_vendor_status_to_probation(auth_client, gov_session):
    """Admin can put a vendor on probation."""
    vendor = gov_session["vendor_bad"]
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "probation", "reason": "High ghost rate"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_status"] == "probation"
    assert data["status_reason"] == "High ghost rate"
    assert data["status_changed_by_email"] == "test@example.com"


@pytest.mark.asyncio
async def test_update_vendor_status_to_blocked(auth_client, gov_session):
    """Admin can block a vendor with category restrictions."""
    vendor = gov_session["vendor_bad"]
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={
            "status": "blocked",
            "reason": "Repeated failures in mold",
            "blocked_categories": ["LEGAL_MOLD"],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_status"] == "blocked"
    assert data["blocked_categories"] == ["LEGAL_MOLD"]


@pytest.mark.asyncio
async def test_update_vendor_status_restore_to_active(auth_client, gov_session):
    """Admin can restore a vendor to active."""
    vendor = gov_session["vendor_bad"]
    # First block
    await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "blocked", "reason": "Test block"},
    )
    # Then restore
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "active", "reason": "Performance improved"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_status"] == "active"
    assert data["blocked_categories"] is None


@pytest.mark.asyncio
async def test_update_vendor_status_invalid_status(auth_client, gov_session):
    """Invalid status value returns 400."""
    vendor = gov_session["vendor_bad"]
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "invalid_status"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_update_vendor_status_not_found(auth_client, gov_session):
    """Non-existent vendor returns 404."""
    resp = await auth_client.patch(
        f"/api/v1/dashboard/vendors/{uuid.uuid4()}/status",
        json={"status": "probation"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_vendor_status_viewer_forbidden(
    make_auth_client, gov_session, viewer_user
):
    """Non-admin users cannot update vendor status."""
    client = await make_auth_client(viewer_user)
    vendor = gov_session["vendor_bad"]
    resp = await client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "probation"},
    )
    assert resp.status_code == 403


# =============================================================================
# Sentinel
# =============================================================================


@pytest.mark.asyncio
async def test_sentinel_returns_alerts(auth_client, gov_session):
    """Sentinel should flag vendor_bad (>60% ghost rate) for blocking."""
    resp = await auth_client.get("/api/v1/dashboard/vendor-sentinel")
    assert resp.status_code == 200
    data = resp.json()

    # Should have at least one alert for vendor_bad
    assert len(data["alerts"]) >= 1

    bad_alert = next(
        (a for a in data["alerts"] if a["vendor_id"] == str(gov_session["vendor_bad"].id)),
        None,
    )
    assert bad_alert is not None
    assert bad_alert["recommended_action"] == "block"
    assert bad_alert["ghost_rate_pct"] > 60
    assert bad_alert["is_high_liability"] is True  # Has LEGAL_MOLD tickets

    # Thresholds should be included
    assert "thresholds" in data
    assert data["thresholds"]["warning_ghost_rate"] == 25.0


@pytest.mark.asyncio
async def test_sentinel_excludes_small_vendors(auth_client, gov_session):
    """Vendors with fewer tickets than min_tickets_for_action should not appear."""
    resp = await auth_client.get("/api/v1/dashboard/vendor-sentinel")
    data = resp.json()
    small_alert = next(
        (a for a in data["alerts"] if a["vendor_id"] == str(gov_session["vendor_small"].id)),
        None,
    )
    assert small_alert is None


@pytest.mark.asyncio
async def test_sentinel_excludes_healthy_vendors(auth_client, gov_session):
    """Healthy vendors (below all thresholds) should not appear."""
    resp = await auth_client.get("/api/v1/dashboard/vendor-sentinel")
    data = resp.json()
    good_alert = next(
        (a for a in data["alerts"] if a["vendor_id"] == str(gov_session["vendor_good"].id)),
        None,
    )
    assert good_alert is None


@pytest.mark.asyncio
async def test_sentinel_excludes_already_blocked(auth_client, gov_session):
    """Already-blocked vendors should not get sentinel alerts."""
    vendor = gov_session["vendor_bad"]
    # Block the vendor
    await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "blocked"},
    )
    resp = await auth_client.get("/api/v1/dashboard/vendor-sentinel")
    data = resp.json()
    bad_alert = next(
        (a for a in data["alerts"] if a["vendor_id"] == str(vendor.id)),
        None,
    )
    assert bad_alert is None


# =============================================================================
# Vendor Governance Settings
# =============================================================================


@pytest.mark.asyncio
async def test_get_governance_defaults(auth_client, gov_session):
    """GET returns default governance settings when none configured."""
    resp = await auth_client.get("/api/v1/organization/vendor-governance")
    assert resp.status_code == 200
    data = resp.json()
    assert data["warning_ghost_rate"] == 25.0
    assert data["probation_ghost_rate"] == 40.0
    assert data["block_ghost_rate"] == 60.0
    assert data["min_tickets_for_action"] == 10
    assert data["high_liability_multiplier"] == 1.5


@pytest.mark.asyncio
async def test_update_governance_settings(auth_client, gov_session):
    """PATCH updates specific thresholds, preserving defaults for unset fields."""
    resp = await auth_client.patch(
        "/api/v1/organization/vendor-governance",
        json={"warning_ghost_rate": 30.0, "min_tickets_for_action": 5},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["warning_ghost_rate"] == 30.0
    assert data["min_tickets_for_action"] == 5
    # Unchanged defaults
    assert data["probation_ghost_rate"] == 40.0
    assert data["block_ghost_rate"] == 60.0


@pytest.mark.asyncio
async def test_governance_settings_persist(auth_client, gov_session):
    """Settings should persist after update."""
    await auth_client.patch(
        "/api/v1/organization/vendor-governance",
        json={"block_ghost_rate": 75.0},
    )
    resp = await auth_client.get("/api/v1/organization/vendor-governance")
    assert resp.status_code == 200
    assert resp.json()["block_ghost_rate"] == 75.0


# =============================================================================
# Vendor Status in Existing Endpoints
# =============================================================================


@pytest.mark.asyncio
async def test_vendor_accountability_includes_status(auth_client, gov_session):
    """VendorAccountability response includes vendor_status."""
    # Set a vendor to probation first
    vendor = gov_session["vendor_bad"]
    await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={"status": "probation", "reason": "Test"},
    )
    resp = await auth_client.get("/api/v1/dashboard/vendor-accountability")
    assert resp.status_code == 200
    data = resp.json()
    bad_v = next(
        (v for v in data["vendors"] if v["vendor_id"] == str(vendor.id)),
        None,
    )
    assert bad_v is not None
    assert bad_v["vendor_status"] == "probation"


@pytest.mark.asyncio
async def test_vendor_deep_dive_includes_governance(auth_client, gov_session):
    """VendorDeepDive response includes governance fields."""
    vendor = gov_session["vendor_bad"]
    await auth_client.patch(
        f"/api/v1/dashboard/vendors/{vendor.id}/status",
        json={
            "status": "blocked",
            "reason": "Poor performance",
            "blocked_categories": ["LEGAL_MOLD"],
        },
    )
    resp = await auth_client.get(
        f"/api/v1/dashboard/vendors/{vendor.id}/deep-dive"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vendor_status"] == "blocked"
    assert data["blocked_categories"] == ["LEGAL_MOLD"]
    assert data["status_reason"] == "Poor performance"
    assert data["status_changed_by_email"] == "test@example.com"


@pytest.mark.asyncio
async def test_vendor_list_includes_status(auth_client, gov_session):
    """GET /dashboard/vendors includes vendor_status."""
    resp = await auth_client.get("/api/v1/dashboard/vendors")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["vendors"]) >= 3
    for v in data["vendors"]:
        assert "vendor_status" in v
