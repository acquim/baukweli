"""Tests for authentication and authorization."""

import uuid
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint_no_auth_required(client):
    """Health endpoint should not require authentication."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_org_isolation(auth_client, async_session, test_org, test_user):
    """User should only see data from their own organization."""
    from src.models.building import Building
    from src.models.organization import Organization

    # Create another org with a building
    other_org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000077"),
        name="Other Organization",
        slug="other-org",
    )
    async_session.add(other_org)
    await async_session.flush()

    # Building in test user's org
    own_building = Building(
        erp_id="OWN-001",
        address="Own Building St",
        org_id=test_org.id,
    )
    async_session.add(own_building)

    # Building in other org
    other_building = Building(
        erp_id="OTHER-001",
        address="Other Building St",
        org_id=other_org.id,
    )
    async_session.add(other_building)
    await async_session.flush()

    # List buildings - should only see own org's building
    response = await auth_client.get("/api/v1/buildings")
    assert response.status_code == 200
    data = response.json()
    erp_ids = [b["erp_id"] for b in data["items"]]
    assert "OWN-001" in erp_ids
    assert "OTHER-001" not in erp_ids


@pytest.mark.asyncio
async def test_org_isolation_ticket_not_found(auth_client, async_session, test_org):
    """Accessing a ticket from another org should return 404."""
    from src.models.building import Building
    from src.models.organization import Organization
    from src.models.ticket import Ticket, TicketStatus

    other_org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000066"),
        name="Another Org",
        slug="another-org",
    )
    async_session.add(other_org)
    await async_session.flush()

    building = Building(
        erp_id="X-001",
        address="Other Org Building",
        org_id=other_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    ticket = Ticket(
        building_id=building.id,
        raw_text="test",
        description_clean="test",
        category="GENERAL",
        status=TicketStatus.DETECTED,
        ticket_created_at=datetime.now(timezone.utc),
        org_id=other_org.id,
    )
    async_session.add(ticket)
    await async_session.flush()

    # Try to access this ticket as test_user (different org)
    response = await auth_client.get(f"/api/v1/tickets/{ticket.id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_authenticated_buildings_list(auth_client, async_session, test_org):
    """Authenticated user can list buildings in their org."""
    from src.models.building import Building

    building = Building(
        erp_id="AUTH-001",
        address="Authenticated Building",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    response = await auth_client.get("/api/v1/buildings")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
