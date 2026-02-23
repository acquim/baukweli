"""Tests for Truth Handover — Verified Resolution Lifecycle.

Covers:
- Status transitions (valid and invalid)
- Auto-verification task creation on WORK_DONE
- Re-repair flow on failed verification
- Delta computation (moisture readings)
- Inspection type (baseline vs verification)
- Ghost resolver with VERIFIED status
- Briefing includes WORK_DONE tickets
"""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.dispatch_task import DispatchTask
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def building(async_session: AsyncSession, test_org):
    b = Building(
        id=uuid.UUID("00000000-0000-4000-a000-100000000001"),
        erp_id="B001",
        address="Teststr. 1, 10115 Berlin",
        floor_count=5,
        units_per_floor=4,
        org_id=test_org.id,
    )
    async_session.add(b)
    await async_session.flush()
    return b


@pytest_asyncio.fixture
async def ticket_detected(async_session: AsyncSession, test_org, building):
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-200000000001"),
        building_id=building.id,
        raw_text="Schimmel im Bad",
        description_clean="Schimmel im Bad",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        ticket_created_at=datetime.utcnow() - timedelta(days=5),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()
    return t


@pytest_asyncio.fixture
async def ticket_inspected(async_session: AsyncSession, test_org, building):
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-200000000002"),
        building_id=building.id,
        raw_text="Schimmel im Schlafzimmer",
        description_clean="Schimmel im Schlafzimmer",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        ticket_created_at=datetime.utcnow() - timedelta(days=3),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()
    return t


@pytest_asyncio.fixture
async def ticket_work_done(async_session: AsyncSession, test_org, building):
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-200000000003"),
        building_id=building.id,
        raw_text="Heizung defekt",
        description_clean="Heizung defekt",
        category="MEP_HEATING",
        status=TicketStatus.WORK_DONE,
        ticket_created_at=datetime.utcnow() - timedelta(days=2),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()
    return t


@pytest_asyncio.fixture
async def ticket_verified(async_session: AsyncSession, test_org, building):
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-200000000004"),
        building_id=building.id,
        raw_text="Leck repariert",
        description_clean="Leck repariert",
        category="MEP_PLUMBING",
        status=TicketStatus.VERIFIED,
        ticket_created_at=datetime.utcnow() - timedelta(days=1),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()
    return t


@pytest_asyncio.fixture
async def caretaker_assignment(async_session: AsyncSession, building, inspector_user, test_org):
    """Assign the inspector user as caretaker for the building."""
    ba = BuildingAssignment(
        building_id=building.id,
        user_id=inspector_user.id,
        org_id=test_org.id,
    )
    async_session.add(ba)
    await async_session.flush()
    return ba


# ---------------------------------------------------------------------------
# Status Transition Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_transition_inspected_to_work_done(
    make_auth_client, test_user, ticket_inspected
):
    """Valid: INSPECTED → WORK_DONE."""
    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket_inspected.id}/status?status=work_done"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "work_done"


@pytest.mark.asyncio
async def test_transition_work_done_to_verified_via_inspection(
    make_auth_client, test_user, async_session, ticket_work_done
):
    """WORK_DONE → VERIFIED happens via verification inspection when delta passes."""
    # Change to LEGAL_MOLD to test moisture threshold path
    ticket_work_done.category = "LEGAL_MOLD"
    await async_session.flush()

    # Create baseline inspection first
    baseline = Inspection(
        ticket_id=ticket_work_done.id,
        metadata_={"moisture_readings": {"zone_a": 85, "zone_b": 70}},
        inspection_type="baseline",
        org_id=test_user.org_id,
    )
    async_session.add(baseline)
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_work_done.id),
            "metadata": {"moisture_readings": {"zone_a": 10, "zone_b": 12}},
            "inspection_type": "verification",
        },
    )
    assert resp.status_code == 200

    # Ticket should now be VERIFIED (both zones below 15% threshold)
    await async_session.refresh(ticket_work_done)
    assert ticket_work_done.status == TicketStatus.VERIFIED


@pytest.mark.asyncio
async def test_transition_verified_to_resolved(
    make_auth_client, test_user, ticket_verified
):
    """Valid: VERIFIED → RESOLVED."""
    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket_verified.id}/status?status=resolved"
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"


@pytest.mark.asyncio
async def test_transition_detected_to_work_done_invalid(
    make_auth_client, test_user, ticket_detected
):
    """Invalid: DETECTED → WORK_DONE should be rejected."""
    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket_detected.id}/status?status=work_done"
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_transition_resolved_blocked(
    make_auth_client, test_user, async_session, test_org, building
):
    """Invalid: RESOLVED → any status should be rejected."""
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-200000000099"),
        building_id=building.id,
        raw_text="Resolved ticket",
        description_clean="Resolved ticket",
        category="GENERAL",
        status=TicketStatus.RESOLVED,
        ticket_created_at=datetime.utcnow(),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.patch(f"/api/v1/tickets/{t.id}/status?status=detected")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_transition_detected_to_assigned(
    make_auth_client, test_user, ticket_detected
):
    """Valid: DETECTED → ASSIGNED."""
    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket_detected.id}/status?status=assigned"
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "assigned"


# ---------------------------------------------------------------------------
# Auto-Verification Task Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_work_done_creates_verification_task(
    make_auth_client, test_user, async_session, ticket_inspected, caretaker_assignment
):
    """Moving to WORK_DONE should auto-create a verification dispatch task."""
    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket_inspected.id}/status?status=work_done"
    )
    assert resp.status_code == 200

    # Check dispatch task was created
    result = await async_session.execute(
        select(DispatchTask).where(
            DispatchTask.source_ticket_id == ticket_inspected.id,
            DispatchTask.task_type == "verification",
        )
    )
    task = result.scalar_one_or_none()
    assert task is not None
    assert task.task_type == "verification"
    assert task.priority.value == "urgent"


@pytest.mark.asyncio
async def test_verification_task_assigned_to_caretaker(
    make_auth_client, test_user, async_session, ticket_inspected,
    inspector_user, caretaker_assignment
):
    """Verification task should be assigned to building's caretaker."""
    client = await make_auth_client(test_user)
    await client.patch(
        f"/api/v1/tickets/{ticket_inspected.id}/status?status=work_done"
    )

    result = await async_session.execute(
        select(DispatchTask).where(
            DispatchTask.source_ticket_id == ticket_inspected.id,
            DispatchTask.task_type == "verification",
        )
    )
    task = result.scalar_one_or_none()
    assert task is not None
    assert task.assigned_to == inspector_user.id


@pytest.mark.asyncio
async def test_verification_task_creates_notification(
    make_auth_client, test_user, async_session, ticket_inspected, caretaker_assignment
):
    """Verification task creation should generate a notification."""
    from src.models.notification import Notification

    client = await make_auth_client(test_user)
    await client.patch(
        f"/api/v1/tickets/{ticket_inspected.id}/status?status=work_done"
    )

    result = await async_session.execute(
        select(Notification).where(Notification.type == "verification_required")
    )
    notifications = result.scalars().all()
    # At least one notification should be created
    assert len(notifications) >= 1


# ---------------------------------------------------------------------------
# Re-Repair Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_failed_verification_creates_re_repair_task(
    make_auth_client, test_user, async_session, ticket_work_done
):
    """Verification with critical readings should create re-repair task."""
    # Create baseline with high moisture
    baseline = Inspection(
        ticket_id=ticket_work_done.id,
        metadata_={"moisture_readings": {"zone_a": 85}},
        inspection_type="baseline",
        org_id=test_user.org_id,
    )
    async_session.add(baseline)
    await async_session.flush()

    # Change category to LEGAL_MOLD for moisture threshold checks
    ticket_work_done.category = "LEGAL_MOLD"
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_work_done.id),
            "metadata": {"moisture_readings": {"zone_a": 20}},
            "inspection_type": "verification",
        },
    )
    assert resp.status_code == 200

    # Check re-repair task was created (20% > 15% threshold)
    result = await async_session.execute(
        select(DispatchTask).where(
            DispatchTask.source_ticket_id == ticket_work_done.id,
            DispatchTask.task_type == "re_repair",
        )
    )
    task = result.scalar_one_or_none()
    assert task is not None


@pytest.mark.asyncio
async def test_re_repair_keeps_work_done_status(
    make_auth_client, test_user, async_session, ticket_work_done
):
    """Failed verification should keep ticket at WORK_DONE."""
    baseline = Inspection(
        ticket_id=ticket_work_done.id,
        metadata_={"moisture_readings": {"zone_a": 85}},
        inspection_type="baseline",
        org_id=test_user.org_id,
    )
    async_session.add(baseline)
    await async_session.flush()

    ticket_work_done.category = "LEGAL_MOLD"
    await async_session.flush()

    client = await make_auth_client(test_user)
    await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_work_done.id),
            "metadata": {"moisture_readings": {"zone_a": 25}},
            "inspection_type": "verification",
        },
    )

    await async_session.refresh(ticket_work_done)
    assert ticket_work_done.status == TicketStatus.WORK_DONE


@pytest.mark.asyncio
async def test_re_repair_preserves_audit_trail(
    make_auth_client, test_user, async_session, ticket_work_done
):
    """Re-repair should preserve the verification inspection in the audit trail."""
    baseline = Inspection(
        ticket_id=ticket_work_done.id,
        metadata_={"moisture_readings": {"zone_a": 85}},
        inspection_type="baseline",
        org_id=test_user.org_id,
    )
    async_session.add(baseline)
    await async_session.flush()

    ticket_work_done.category = "LEGAL_MOLD"
    await async_session.flush()

    client = await make_auth_client(test_user)
    await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_work_done.id),
            "metadata": {"moisture_readings": {"zone_a": 22}},
            "inspection_type": "verification",
        },
    )

    # Both baseline and verification inspections should exist
    result = await async_session.execute(
        select(Inspection).where(Inspection.ticket_id == ticket_work_done.id)
    )
    inspections = result.scalars().all()
    types = {i.inspection_type for i in inspections}
    assert "baseline" in types
    assert "verification" in types


# ---------------------------------------------------------------------------
# Delta Computation Tests
# ---------------------------------------------------------------------------


def test_delta_legal_mold_success():
    """85% → 12% moisture = success (below 15% threshold)."""
    from src.services.verification import compute_inspection_delta

    baseline = Inspection(
        id=uuid.uuid4(),
        ticket_id=uuid.uuid4(),
        metadata_={"moisture_readings": {"zone_a": 85, "zone_b": 70}},
        inspection_type="baseline",
        org_id=uuid.uuid4(),
    )
    verification = Inspection(
        id=uuid.uuid4(),
        ticket_id=uuid.uuid4(),
        metadata_={"moisture_readings": {"zone_a": 12, "zone_b": 10}},
        inspection_type="verification",
        org_id=uuid.uuid4(),
    )
    delta = compute_inspection_delta([baseline], [verification], "LEGAL_MOLD")
    assert delta["delta"]["verdict"] == "success"
    assert delta["meets_threshold"] is True
    assert delta["delta"]["moisture_change_pct"] < 0


def test_delta_legal_mold_critical():
    """85% → 20% moisture = critical (above 15% threshold)."""
    from src.services.verification import compute_inspection_delta

    baseline = Inspection(
        id=uuid.uuid4(),
        ticket_id=uuid.uuid4(),
        metadata_={"moisture_readings": {"zone_a": 85}},
        inspection_type="baseline",
        org_id=uuid.uuid4(),
    )
    verification = Inspection(
        id=uuid.uuid4(),
        ticket_id=uuid.uuid4(),
        metadata_={"moisture_readings": {"zone_a": 20}},
        inspection_type="verification",
        org_id=uuid.uuid4(),
    )
    delta = compute_inspection_delta([baseline], [verification], "LEGAL_MOLD")
    assert delta["meets_threshold"] is False
    assert delta["delta"]["verdict"] in ("critical", "improved")


def test_delta_no_baseline_fallback():
    """No baseline data — should fallback gracefully."""
    from src.services.verification import compute_inspection_delta

    verification = Inspection(
        id=uuid.uuid4(),
        ticket_id=uuid.uuid4(),
        metadata_={},
        inspection_type="verification",
        org_id=uuid.uuid4(),
    )
    delta = compute_inspection_delta([], [verification], "GENERAL")
    assert delta["delta"]["verdict"] in ("no_data", "success", "improved")
    # Should still return a valid structure
    assert "meets_threshold" in delta


# ---------------------------------------------------------------------------
# Inspection Type Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_baseline_inspection_default(
    make_auth_client, test_user, async_session, ticket_detected, building
):
    """Inspection without explicit type should default to 'baseline'."""
    # Move to ASSIGNED first, then inspection will move to INSPECTED
    ticket_detected.status = TicketStatus.ASSIGNED
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_detected.id),
            "metadata": {},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["inspection_type"] == "baseline"


@pytest.mark.asyncio
async def test_create_verification_inspection(
    make_auth_client, test_user, async_session, ticket_work_done
):
    """Verification inspection should be created with correct type."""
    # Add baseline first
    baseline = Inspection(
        ticket_id=ticket_work_done.id,
        metadata_={},
        inspection_type="baseline",
        org_id=test_user.org_id,
    )
    async_session.add(baseline)
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_work_done.id),
            "metadata": {},
            "inspection_type": "verification",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["inspection_type"] == "verification"


@pytest.mark.asyncio
async def test_verification_requires_work_done_status(
    make_auth_client, test_user, ticket_inspected
):
    """Verification inspection on non-WORK_DONE ticket should be rejected."""
    client = await make_auth_client(test_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket_inspected.id),
            "metadata": {},
            "inspection_type": "verification",
        },
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Ghost Resolver Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ghost_not_resolved_at_work_done(async_session, test_org, building):
    """Ghost cluster should NOT resolve when ticket is at WORK_DONE."""
    from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete

    t1 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-300000000001"),
        building_id=building.id,
        raw_text="Ghost 1",
        description_clean="Ghost 1",
        category="LEGAL_MOLD",
        status=TicketStatus.WORK_DONE,
        ticket_created_at=datetime.utcnow(),
        is_ghost=True,
        ghost_related_ids=None,
        org_id=test_org.id,
    )
    t2 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-300000000002"),
        building_id=building.id,
        raw_text="Ghost 2",
        description_clean="Ghost 2",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        ticket_created_at=datetime.utcnow(),
        is_ghost=True,
        ghost_related_ids=None,
        org_id=test_org.id,
    )
    # Link them
    t1.ghost_related_ids = [str(t2.id)]
    t2.ghost_related_ids = [str(t1.id)]

    async_session.add_all([t1, t2])
    await async_session.flush()

    cleared = await resolve_ghost_cluster_if_complete(async_session, t2, test_org.id)
    # WORK_DONE is NOT terminal — cluster should not resolve
    assert cleared == 0
    assert t1.is_ghost is True


@pytest.mark.asyncio
async def test_ghost_resolved_at_verified(async_session, test_org, building):
    """Ghost cluster SHOULD resolve when all are VERIFIED/INSPECTED/RESOLVED."""
    from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete

    t1 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-400000000001"),
        building_id=building.id,
        raw_text="Ghost A",
        description_clean="Ghost A",
        category="LEGAL_MOLD",
        status=TicketStatus.VERIFIED,
        ticket_created_at=datetime.utcnow(),
        is_ghost=True,
        ghost_related_ids=None,
        org_id=test_org.id,
    )
    t2 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-400000000002"),
        building_id=building.id,
        raw_text="Ghost B",
        description_clean="Ghost B",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        ticket_created_at=datetime.utcnow(),
        is_ghost=True,
        ghost_related_ids=None,
        org_id=test_org.id,
    )
    t1.ghost_related_ids = [str(t2.id)]
    t2.ghost_related_ids = [str(t1.id)]

    async_session.add_all([t1, t2])
    await async_session.flush()

    cleared = await resolve_ghost_cluster_if_complete(async_session, t1, test_org.id)
    assert cleared == 2
    assert t1.is_ghost is False
    assert t2.is_ghost is False


# ---------------------------------------------------------------------------
# Briefing Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_briefing_includes_work_done_tickets(
    make_auth_client, test_user, async_session, building, test_org
):
    """Briefing should include WORK_DONE tickets in priorities."""
    t = Ticket(
        building_id=building.id,
        raw_text="Work done ticket",
        description_clean="Work done ticket",
        category="LEGAL_MOLD",
        status=TicketStatus.WORK_DONE,
        ticket_created_at=datetime.utcnow() - timedelta(hours=2),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.get(f"/api/v1/briefing/{building.id}/priorities")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_open_tickets"] >= 1
    # The WORK_DONE ticket should appear in priorities
    ticket_ids = [p["id"] for p in data["priorities"]]
    assert str(t.id) in ticket_ids
