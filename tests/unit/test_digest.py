"""Tests for digest service and settings endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.services.digest import compute_digest_data, render_digest_html, _is_digest_due


# --- Unit tests ---


def test_render_digest_html():
    data = {
        "total_tickets": 50,
        "unresolved_tickets": 12,
        "ghost_tickets": 3,
        "sla_compliance_pct": 85.0,
        "sla_breached_count": 2,
        "sla_at_risk_count": 4,
        "generated_at": "2024-01-15T10:00:00",
    }
    html = render_digest_html(data, "Test Org", "weekly")
    assert "Test Org" in html
    assert "Weekly" in html
    assert "50" in html
    assert "85.0" in html


def test_is_digest_due_disabled():
    class FakeOrg:
        settings = {"digest": {"frequency": "disabled"}}
    assert _is_digest_due(FakeOrg()) is False


def test_is_digest_due_never_sent():
    class FakeOrg:
        settings = {"digest": {"frequency": "weekly"}}
    assert _is_digest_due(FakeOrg()) is True


def test_is_digest_due_weekly_not_yet():
    class FakeOrg:
        settings = {
            "digest": {
                "frequency": "weekly",
                "last_sent_at": (datetime.utcnow() - timedelta(days=3)).isoformat(),
            }
        }
    assert _is_digest_due(FakeOrg()) is False


def test_is_digest_due_weekly_overdue():
    class FakeOrg:
        settings = {
            "digest": {
                "frequency": "weekly",
                "last_sent_at": (datetime.utcnow() - timedelta(days=8)).isoformat(),
            }
        }
    assert _is_digest_due(FakeOrg()) is True


def test_is_digest_due_monthly_overdue():
    class FakeOrg:
        settings = {
            "digest": {
                "frequency": "monthly",
                "last_sent_at": (datetime.utcnow() - timedelta(days=35)).isoformat(),
            }
        }
    assert _is_digest_due(FakeOrg()) is True


# --- Integration tests ---


@pytest_asyncio.fixture
async def digest_data(async_session: AsyncSession, test_org):
    """Create buildings and tickets for digest testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b30"),
        erp_id="B-DIG-001",
        address="Digest Test St",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    now = datetime.utcnow()
    for i in range(5):
        t = Ticket(
            building_id=building.id,
            raw_text=f"Digest ticket {i}",
            description_clean=f"Digest ticket {i}",
            category="LEGAL_MOLD",
            status=TicketStatus.DETECTED if i < 3 else TicketStatus.RESOLVED,
            is_ghost=i == 0,
            ticket_created_at=now - timedelta(days=i * 5),
            org_id=test_org.id,
        )
        async_session.add(t)
    await async_session.flush()
    return building


@pytest.mark.asyncio
async def test_compute_digest_data(async_session, test_org, digest_data):
    data = await compute_digest_data(async_session, test_org.id)
    assert data["total_tickets"] == 5
    assert data["unresolved_tickets"] == 3
    assert data["ghost_tickets"] == 1
    assert "sla_compliance_pct" in data
    assert "generated_at" in data


@pytest.mark.asyncio
async def test_digest_settings_crud(auth_client: AsyncClient):
    # Get defaults
    resp = await auth_client.get("/api/v1/organization/digest-settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["frequency"] == "disabled"

    # Update
    resp = await auth_client.patch(
        "/api/v1/organization/digest-settings",
        json={"frequency": "weekly", "day_of_week": 1},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["frequency"] == "weekly"
    assert data["day_of_week"] == 1


@pytest.mark.asyncio
async def test_digest_preview(auth_client: AsyncClient, digest_data):
    resp = await auth_client.post("/api/v1/organization/digest-preview")
    assert resp.status_code == 200
    data = resp.json()
    assert "html" in data
    assert "Baukweli" in data["html"]
