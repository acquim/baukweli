"""Tests for compliance / auditor dashboard endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.audit_log import AuditLog
from src.models.building import Building
from src.models.inspection import Inspection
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

    # Add audit log entries
    for i, t in enumerate(tickets[:2]):
        log = AuditLog(
            ticket_id=t.id,
            user_id=test_user.id,
            org_id=test_org.id,
            action="status_changed",
            details={"new_status": "assigned"},
        )
        async_session.add(log)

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
