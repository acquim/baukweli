"""Tests for SLA tracking service and endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.services.sla import compute_sla_status, find_breached_tickets, compute_sla_overview, get_sla_config, DEFAULT_SLA


# --- Unit tests for service functions ---


def test_compute_sla_on_track():
    now = datetime(2024, 1, 15, 12, 0)
    created = datetime(2024, 1, 15, 10, 0)  # 2h ago
    result = compute_sla_status(created, "LEGAL_MOLD", now=now)
    assert result["status"] == "on_track"
    assert result["remaining_hours"] is not None


def test_compute_sla_at_risk():
    now = datetime(2024, 1, 16, 12, 0)
    created = datetime(2024, 1, 15, 10, 0)  # 26h ago — past 24h response deadline
    result = compute_sla_status(created, "LEGAL_MOLD", now=now)
    assert result["status"] == "at_risk"


def test_compute_sla_breached():
    now = datetime(2024, 2, 1, 10, 0)
    created = datetime(2024, 1, 15, 10, 0)  # 17 days ago — past 14-day resolution
    result = compute_sla_status(created, "LEGAL_MOLD", now=now)
    assert result["status"] == "breached"
    assert result["remaining_hours"] is None


def test_compute_sla_safety_fire_short_window():
    now = datetime(2024, 1, 15, 15, 0)
    created = datetime(2024, 1, 15, 10, 0)  # 5h ago — past 4h response
    result = compute_sla_status(created, "SAFETY_FIRE", now=now)
    assert result["status"] == "at_risk"


def test_compute_sla_default_category():
    now = datetime(2024, 1, 15, 12, 0)
    created = datetime(2024, 1, 15, 10, 0)
    result = compute_sla_status(created, "UNKNOWN_CATEGORY", now=now)
    assert result["status"] == "on_track"
    # Uses default 72h response, 30d resolution


def test_get_sla_config_no_org():
    cfg = get_sla_config(None, "LEGAL_MOLD")
    assert cfg["response_hours"] == 24
    assert cfg["resolution_days"] == 14


def test_get_sla_config_default_fallback():
    cfg = get_sla_config(None, "SOME_RANDOM")
    assert cfg == DEFAULT_SLA["default"]


# --- Integration tests for endpoints ---


@pytest_asyncio.fixture
async def buildings_and_tickets(async_session: AsyncSession, test_org):
    """Create buildings and tickets for SLA testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b01"),
        erp_id="B-SLA-001",
        address="SLA Test St 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    now = datetime.utcnow()
    tickets = []

    # On-track ticket (created 1h ago, LEGAL_MOLD)
    t1 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c01"),
        building_id=building.id,
        raw_text="Mold test",
        description_clean="Mold test",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        ticket_created_at=now - timedelta(hours=1),
        org_id=test_org.id,
    )
    # Breached ticket (created 30 days ago, LEGAL_MOLD — 14d resolution)
    t2 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c02"),
        building_id=building.id,
        raw_text="Mold breach",
        description_clean="Mold breach",
        category="LEGAL_MOLD",
        status=TicketStatus.ASSIGNED,
        ticket_created_at=now - timedelta(days=30),
        org_id=test_org.id,
    )
    # At-risk ticket (created 26h ago, LEGAL_MOLD — past 24h response)
    t3 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c03"),
        building_id=building.id,
        raw_text="Mold at risk",
        description_clean="Mold at risk",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        ticket_created_at=now - timedelta(hours=26),
        org_id=test_org.id,
    )
    # Resolved ticket — should not be counted
    t4 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c04"),
        building_id=building.id,
        raw_text="Resolved",
        description_clean="Resolved",
        category="LEGAL_MOLD",
        status=TicketStatus.RESOLVED,
        ticket_created_at=now - timedelta(days=60),
        org_id=test_org.id,
    )

    for t in [t1, t2, t3, t4]:
        async_session.add(t)
        tickets.append(t)

    await async_session.flush()
    return {"building": building, "tickets": tickets}


@pytest.mark.asyncio
async def test_find_breached_tickets(async_session: AsyncSession, test_org, buildings_and_tickets):
    breached = await find_breached_tickets(async_session, test_org.id)
    assert len(breached) == 1
    assert breached[0].raw_text == "Mold breach"


@pytest.mark.asyncio
async def test_compute_sla_overview(async_session: AsyncSession, test_org, buildings_and_tickets):
    overview = await compute_sla_overview(async_session, test_org.id)
    assert overview["total_tracked"] == 3  # excludes resolved
    assert overview["breached_count"] == 1
    assert overview["at_risk_count"] == 1
    assert overview["on_track_count"] == 1


@pytest.mark.asyncio
async def test_sla_overview_endpoint(auth_client: AsyncClient, buildings_and_tickets):
    resp = await auth_client.get("/api/v1/dashboard/sla-overview")
    assert resp.status_code == 200
    data = resp.json()
    assert "compliance_pct" in data
    assert "by_category" in data
    assert data["total_tracked"] == 3


@pytest.mark.asyncio
async def test_sla_settings_crud(auth_client: AsyncClient):
    # Get defaults
    resp = await auth_client.get("/api/v1/organization/sla-settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["LEGAL_MOLD"]["response_hours"] == 24

    # Update
    resp = await auth_client.patch(
        "/api/v1/organization/sla-settings",
        json={"LEGAL_MOLD": {"response_hours": 12}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["LEGAL_MOLD"]["response_hours"] == 12
    assert data["LEGAL_MOLD"]["resolution_days"] == 14  # unchanged


@pytest.mark.asyncio
async def test_sla_overview_viewer_forbidden(
    async_session: AsyncSession, test_org, viewer_user, make_auth_client, buildings_and_tickets
):
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/dashboard/sla-overview")
    assert resp.status_code == 403
