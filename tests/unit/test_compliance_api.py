"""Tests for compliance / auditor dashboard endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select

from src.models.audit_log import AuditLog
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.notification import Notification
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor


@pytest_asyncio.fixture
async def compliance_data(async_session: AsyncSession, test_org, test_user):
    """Create data for compliance testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b40"),
        erp_id="B-COMP-001",
        address="Compliance Test St",
        org_id=test_org.id,
    )
    async_session.add(building)

    vendor = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d40"),
        name="Compliance Vendor",
        org_id=test_org.id,
        vendor_status="warning",
    )
    async_session.add(vendor)
    await async_session.flush()

    now = datetime.utcnow()
    tickets = []
    for i in range(4):
        t = Ticket(
            id=uuid.UUID(f"00000000-0000-4000-a000-0000000000{i+40:02x}"),
            building_id=building.id,
            raw_text=f"Compliance ticket {i}",
            description_clean=f"Compliance ticket {i}",
            category="LEGAL_MOLD" if i < 2 else "MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            ticket_created_at=now - timedelta(days=i * 5),
            org_id=test_org.id,
        )
        async_session.add(t)
        tickets.append(t)
    await async_session.flush()

    # Add an inspection for ticket 0
    insp = Inspection(
        id=uuid.UUID("00000000-0000-4000-a000-000000000e40"),
        ticket_id=tickets[0].id,
        inspector_id=test_user.id,
        org_id=test_org.id,
    )
    async_session.add(insp)

    # Add audit log entries with different actions
    log1 = AuditLog(
        ticket_id=tickets[0].id,
        user_id=test_user.id,
        org_id=test_org.id,
        action="status_changed",
        details={"new_status": "assigned"},
    )
    async_session.add(log1)

    log2 = AuditLog(
        ticket_id=tickets[1].id,
        user_id=test_user.id,
        org_id=test_org.id,
        action="inspection_created",
        details={"inspection_id": "some-id"},
    )
    async_session.add(log2)

    await async_session.flush()
    return {"building": building, "tickets": tickets, "vendor": vendor}


@pytest.mark.asyncio
async def test_compliance_overview(auth_client: AsyncClient, compliance_data):
    resp = await auth_client.get("/api/v1/dashboard/compliance-overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_buildings"] == 1
    assert data["total_tickets"] == 4
    assert data["total_inspections"] == 1
    assert len(data["evidence_by_category"]) == 2
    assert "sla_compliance_pct" in data
    assert "vendor_governance_summary" in data


@pytest.mark.asyncio
async def test_compliance_overview_weighted_fields(auth_client: AsyncClient, compliance_data):
    """Enhanced compliance overview includes weighted evidence metrics."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-overview")
    assert resp.status_code == 200
    data = resp.json()
    # New weighted fields should be present
    assert "weighted_evidence_avg" in data
    assert "critical_gap_count" in data
    assert "high_liability_gap_count" in data
    assert "buildings_below_threshold" in data
    # 4 tickets, only 1 has inspection (no moisture/photos), so weighted avg should be low
    assert data["weighted_evidence_avg"] < 50
    # LEGAL_MOLD tickets without full evidence should have critical gaps
    assert data["critical_gap_count"] >= 1


@pytest.mark.asyncio
async def test_compliance_overview_auditor_allowed(
    async_session, test_org, auditor_user, make_auth_client, compliance_data
):
    client = await make_auth_client(auditor_user)
    resp = await client.get("/api/v1/dashboard/compliance-overview")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_compliance_overview_viewer_denied(
    async_session, test_org, viewer_user, make_auth_client, compliance_data
):
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/dashboard/compliance-overview")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_audit_activity(auth_client: AsyncClient, compliance_data):
    resp = await auth_client.get("/api/v1/dashboard/audit-activity")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["entries"]) == 2
    entry = data["entries"][0]
    assert "ticket_id" in entry
    assert "action" in entry
    assert "user_email" in entry


@pytest.mark.asyncio
async def test_audit_activity_action_category(auth_client: AsyncClient, compliance_data):
    """Audit activity entries include action_category classification."""
    resp = await auth_client.get("/api/v1/dashboard/audit-activity")
    assert resp.status_code == 200
    data = resp.json()
    # We have status_changed and inspection_created
    categories = {e["action_category"] for e in data["entries"] if e["action_category"]}
    assert "status_change" in categories
    assert "shield_event" in categories


@pytest.mark.asyncio
async def test_audit_activity_filter_by_action_category(auth_client: AsyncClient, compliance_data):
    """Filter audit activity by action_category."""
    resp = await auth_client.get("/api/v1/dashboard/audit-activity?action_category=shield_event")
    assert resp.status_code == 200
    data = resp.json()
    # Only inspection_created matches shield_event
    assert data["total"] == 1
    assert data["entries"][0]["action"] == "inspection_created"
    assert data["entries"][0]["action_category"] == "shield_event"


@pytest.mark.asyncio
async def test_audit_activity_pagination(auth_client: AsyncClient, compliance_data):
    resp = await auth_client.get("/api/v1/dashboard/audit-activity?page=1&page_size=1")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["entries"]) == 1
    assert data["total"] == 2


@pytest.mark.asyncio
async def test_compliance_export(auth_client: AsyncClient, compliance_data):
    resp = await auth_client.get("/api/v1/dashboard/compliance-export")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    lines = resp.text.strip().splitlines()
    assert lines[0].strip() == "metric,value"


@pytest.mark.asyncio
async def test_compliance_org_scoping(
    async_session, test_org, make_auth_client, compliance_data
):
    """Data from other orgs should not appear."""
    from src.models.organization import Organization
    from src.models.user import User, UserRole

    other_org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000075"),
        name="Other Org Compliance",
        slug="other-org-comp",
    )
    async_session.add(other_org)
    await async_session.flush()

    other_user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000076"),
        auth0_sub="test|other-comp",
        email="other-comp@example.com",
        name="Other Comp User",
        role=UserRole.ADMIN,
        org_id=other_org.id,
        is_active=True,
    )
    async_session.add(other_user)
    await async_session.flush()
    other_user.organization = other_org

    client = await make_auth_client(other_user)
    resp = await client.get("/api/v1/dashboard/compliance-overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_tickets"] == 0
    assert data["total_buildings"] == 0


# --- Compliance Gaps Endpoint ---


@pytest.mark.asyncio
async def test_compliance_gaps(auth_client: AsyncClient, compliance_data):
    """Compliance-gaps returns tickets with missing evidence."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-gaps")
    assert resp.status_code == 200
    data = resp.json()
    # All 4 tickets have gaps (ticket 0 has inspection but missing moisture/photos)
    assert data["total"] >= 3
    assert "gaps" in data
    assert "critical_count" in data
    assert "high_count" in data
    assert "avg_weighted_score" in data
    # Check gap structure
    if data["gaps"]:
        gap = data["gaps"][0]
        assert "ticket_id" in gap
        assert "category" in gap
        assert "missing_items" in gap
        assert "weighted_score" in gap
        assert "criticality" in gap


@pytest.mark.asyncio
async def test_compliance_gaps_filter_category(auth_client: AsyncClient, compliance_data):
    """Filter compliance-gaps by category."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-gaps?category=LEGAL_MOLD")
    assert resp.status_code == 200
    data = resp.json()
    for gap in data["gaps"]:
        assert gap["category"] == "LEGAL_MOLD"


@pytest.mark.asyncio
async def test_compliance_gaps_filter_criticality(auth_client: AsyncClient, compliance_data):
    """Filter compliance-gaps by criticality."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-gaps?criticality=critical")
    assert resp.status_code == 200
    data = resp.json()
    for gap in data["gaps"]:
        assert gap["criticality"] == "critical"


@pytest.mark.asyncio
async def test_compliance_gaps_pagination(auth_client: AsyncClient, compliance_data):
    """Compliance-gaps supports pagination."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-gaps?page=1&page_size=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["gaps"]) <= 2


@pytest.mark.asyncio
async def test_compliance_gaps_weighted_scoring(auth_client: AsyncClient, compliance_data):
    """LEGAL_MOLD tickets should have different weighted scores than GENERAL."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-gaps")
    assert resp.status_code == 200
    data = resp.json()
    # Find a LEGAL_MOLD gap vs a MEP_PLUMBING gap
    mold_gaps = [g for g in data["gaps"] if g["category"] == "LEGAL_MOLD"]
    plumbing_gaps = [g for g in data["gaps"] if g["category"] == "MEP_PLUMBING"]
    # Both should exist
    assert len(mold_gaps) >= 1
    assert len(plumbing_gaps) >= 1
    # LEGAL_MOLD has more evidence requirements, so weighted score will differ
    # The LEGAL_MOLD ticket without inspection should have lower score
    mold_no_insp = [g for g in mold_gaps if "inspection" in g["missing_items"]]
    if mold_no_insp:
        assert mold_no_insp[0]["weighted_score"] == 0.0


@pytest.mark.asyncio
async def test_compliance_gaps_viewer_denied(
    async_session, test_org, viewer_user, make_auth_client, compliance_data
):
    """VIEWER role should not access compliance-gaps."""
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/dashboard/compliance-gaps")
    assert resp.status_code == 403


# --- Evidence Analyzer Unit Tests ---


@pytest.mark.asyncio
async def test_evidence_analyzer_ticket_gaps():
    """Test analyze_ticket_gaps directly."""
    from src.services.evidence_analyzer import analyze_ticket_gaps

    # Create a mock ticket
    class MockTicket:
        def __init__(self, category, is_ghost=False):
            self.id = uuid.uuid4()
            self.category = category
            self.is_ghost = is_ghost

    # LEGAL_MOLD with no inspections → critical
    ticket = MockTicket("LEGAL_MOLD")
    result = analyze_ticket_gaps(ticket, [])
    assert result["weighted_score"] == 0.0
    assert result["criticality"] == "critical"
    assert "inspection" in result["missing_items"]
    assert "moisture_reading" in result["missing_items"]
    assert "photos" in result["missing_items"]

    # GENERAL category with no inspections → less critical
    ticket2 = MockTicket("GENERAL")
    result2 = analyze_ticket_gaps(ticket2, [])
    assert result2["criticality"] in ("high", "medium")  # Not critical since not high-liability


@pytest.mark.asyncio
async def test_evidence_analyzer_full_evidence():
    """Ticket with full evidence should score 100%."""
    from src.services.evidence_analyzer import analyze_ticket_gaps

    class MockTicket:
        def __init__(self):
            self.id = uuid.uuid4()
            self.category = "MEP_PLUMBING"
            self.is_ghost = False

    class MockInspection:
        def __init__(self):
            self.metadata_ = {"moisture_readings": [{"zone": "wall", "value": 55}]}
            self.metadata = self.metadata_
            self.photo_urls = ["photo1.jpg"]
            self.latitude = 52.5
            self.longitude = 13.4
            self.notes = "Mieter berichtet Wasserschaden"

    ticket = MockTicket()
    insp = MockInspection()
    result = analyze_ticket_gaps(ticket, [insp])
    assert result["weighted_score"] == 100.0
    assert result["missing_items"] == []
    assert result["criticality"] == "low"


# --- Action Category Classification ---


def test_action_category_classification():
    """Test that action categories are correctly classified."""
    from src.api.v1.schemas.compliance import classify_action

    assert classify_action("inspection_created") == "shield_event"
    assert classify_action("photo_uploaded") == "shield_event"
    assert classify_action("status_changed") == "status_change"
    assert classify_action("dispatch_created") == "dispatch"
    assert classify_action("vendor_status_changed") == "governance"
    assert classify_action("ticket_viewed") == "view"
    assert classify_action("unknown_action") is None


# --- Compliance Nudge ---


@pytest.mark.asyncio
async def test_compliance_nudge_creates_notification(
    async_session: AsyncSession, test_org, test_user, compliance_data
):
    """Compliance nudge should create notifications for critical gaps."""
    from src.models.organization import Organization
    from src.services.sentinel_scheduler import _run_compliance_nudge

    # Make ticket old enough (>7 days)
    tickets = compliance_data["tickets"]
    now = datetime.utcnow()
    for t in tickets:
        t.ticket_created_at = now - timedelta(days=14)
    await async_session.flush()

    org = await async_session.get(Organization, test_org.id)
    await _run_compliance_nudge(async_session, org)
    await async_session.flush()

    # Check notifications were created
    result = await async_session.execute(
        select(Notification).where(
            Notification.org_id == test_org.id,
            Notification.type == "compliance_nudge",
        )
    )
    notifications = result.scalars().all()
    # At least LEGAL_MOLD ticket 1 (without inspection) should trigger a nudge
    assert len(notifications) >= 1
    assert "Evidence gap" in notifications[0].title


@pytest.mark.asyncio
async def test_compliance_nudge_throttled(
    async_session: AsyncSession, test_org, test_user, compliance_data
):
    """Compliance nudge should not re-send within 7 days."""
    from sqlalchemy import func as sa_func

    from src.models.organization import Organization
    from src.services.sentinel_scheduler import _run_compliance_nudge

    # Make tickets old
    now = datetime.utcnow()
    for t in compliance_data["tickets"]:
        t.ticket_created_at = now - timedelta(days=14)
    await async_session.flush()

    org = await async_session.get(Organization, test_org.id)

    # First run
    await _run_compliance_nudge(async_session, org)
    await async_session.flush()

    count1 = await async_session.scalar(
        select(sa_func.count()).select_from(
            select(Notification.id).where(
                Notification.type == "compliance_nudge",
                Notification.org_id == test_org.id,
            ).subquery()
        )
    )

    # Second run (should be throttled)
    await _run_compliance_nudge(async_session, org)
    await async_session.flush()

    count2 = await async_session.scalar(
        select(sa_func.count()).select_from(
            select(Notification.id).where(
                Notification.type == "compliance_nudge",
                Notification.org_id == test_org.id,
            ).subquery()
        )
    )

    # Count should not increase
    assert count2 == count1


# --- Compliance Report PDF ---


@pytest.mark.asyncio
async def test_compliance_report_pdf(auth_client: AsyncClient, compliance_data):
    """Compliance report endpoint returns a PDF."""
    resp = await auth_client.get("/api/v1/dashboard/compliance-report")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"
