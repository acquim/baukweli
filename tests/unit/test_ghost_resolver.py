"""Tests for ghost cluster resolution."""

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete


@pytest_asyncio.fixture
async def ghost_building(async_session: AsyncSession, test_org):
    """Create a test building for ghost resolver tests."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000010"),
        erp_id="GHOST-B1",
        address="Ghost Test Street 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()
    return building


def _make_ticket(
    tid: str,
    building_id: uuid.UUID,
    org_id: uuid.UUID,
    *,
    is_ghost: bool = True,
    ghost_related_ids: list[str] | None = None,
    status: TicketStatus = TicketStatus.DETECTED,
) -> Ticket:
    """Helper to create a ghost ticket."""
    return Ticket(
        id=uuid.UUID(tid),
        building_id=building_id,
        org_id=org_id,
        raw_text="test",
        description_clean="test",
        category="GENERAL",
        is_ghost=is_ghost,
        ghost_related_ids=ghost_related_ids,
        status=status,
        ticket_created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_cluster_of_2_partial_no_change(
    async_session: AsyncSession, test_org, ghost_building
):
    """Cluster of 2 tickets, only 1 inspected → no change."""
    t1_id = "00000000-0000-4000-a000-000000000001"
    t2_id = "00000000-0000-4000-a000-000000000002"

    t1 = _make_ticket(
        t1_id, ghost_building.id, test_org.id,
        ghost_related_ids=[t2_id],
        status=TicketStatus.INSPECTED,
    )
    t2 = _make_ticket(
        t2_id, ghost_building.id, test_org.id,
        ghost_related_ids=[t1_id],
        status=TicketStatus.DETECTED,  # NOT inspected
    )

    async_session.add_all([t1, t2])
    await async_session.flush()

    flipped = await resolve_ghost_cluster_if_complete(async_session, t1, test_org.id)

    assert flipped == 0
    # Both should still be ghosts
    result = await async_session.execute(
        select(Ticket).where(Ticket.id.in_([uuid.UUID(t1_id), uuid.UUID(t2_id)]))
    )
    for t in result.scalars().all():
        assert t.is_ghost is True


@pytest.mark.asyncio
async def test_cluster_of_3_all_inspected_flips(
    async_session: AsyncSession, test_org, ghost_building
):
    """Cluster of 3, all inspected → all flipped to is_ghost=False."""
    t1_id = "00000000-0000-4000-a000-000000000011"
    t2_id = "00000000-0000-4000-a000-000000000012"
    t3_id = "00000000-0000-4000-a000-000000000013"

    t1 = _make_ticket(
        t1_id, ghost_building.id, test_org.id,
        ghost_related_ids=[t2_id],
        status=TicketStatus.INSPECTED,
    )
    t2 = _make_ticket(
        t2_id, ghost_building.id, test_org.id,
        ghost_related_ids=[t1_id, t3_id],
        status=TicketStatus.RESOLVED,
    )
    t3 = _make_ticket(
        t3_id, ghost_building.id, test_org.id,
        ghost_related_ids=[t2_id],
        status=TicketStatus.INSPECTED,
    )

    async_session.add_all([t1, t2, t3])
    await async_session.flush()

    flipped = await resolve_ghost_cluster_if_complete(async_session, t1, test_org.id)

    assert flipped == 3
    result = await async_session.execute(
        select(Ticket).where(
            Ticket.id.in_([uuid.UUID(t1_id), uuid.UUID(t2_id), uuid.UUID(t3_id)])
        )
    )
    for t in result.scalars().all():
        assert t.is_ghost is False


@pytest.mark.asyncio
async def test_non_ghost_ticket_noop(
    async_session: AsyncSession, test_org, ghost_building
):
    """Non-ghost ticket → no-op, returns 0."""
    t = _make_ticket(
        "00000000-0000-4000-a000-000000000021",
        ghost_building.id,
        test_org.id,
        is_ghost=False,
        status=TicketStatus.INSPECTED,
    )
    async_session.add(t)
    await async_session.flush()

    flipped = await resolve_ghost_cluster_if_complete(async_session, t, test_org.id)
    assert flipped == 0
