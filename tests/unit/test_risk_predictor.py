"""Tests for predictive risk scoring service and endpoint."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.services.risk_predictor import (
    _compute_riser_contamination_score,
    _compute_trajectory,
    predict_building_risk,
    predict_portfolio_risk,
    refresh_building_risk,
    refresh_org_building_risks,
)


# --- Unit tests ---

def test_trajectory_rising():
    assert _compute_trajectory(5.0, 2.0) == "rising"


def test_trajectory_declining():
    assert _compute_trajectory(2.0, 5.0) == "declining"


def test_trajectory_stable():
    assert _compute_trajectory(3.0, 3.0) == "stable"


def test_trajectory_from_zero():
    assert _compute_trajectory(5.0, 0.0) == "rising"


def test_trajectory_both_zero():
    assert _compute_trajectory(0.0, 0.0) == "stable"


# --- Integration tests ---


@pytest_asyncio.fixture
async def risk_data(async_session: AsyncSession, test_org):
    """Create buildings and tickets for risk prediction."""
    now = datetime.utcnow()

    b1 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b20"),
        erp_id="B-RISK-001",
        address="Risk Test St 1",
        org_id=test_org.id,
    )
    b2 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b21"),
        erp_id="B-RISK-002",
        address="Risk Test St 2",
        org_id=test_org.id,
    )
    async_session.add(b1)
    async_session.add(b2)
    await async_session.flush()

    # Building 1: many recent tickets, some ghosts → high risk
    for i in range(8):
        t = Ticket(
            building_id=b1.id,
            raw_text=f"Risk ticket {i}",
            description_clean=f"Risk ticket {i}",
            category="LEGAL_MOLD" if i < 4 else "MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            is_ghost=i < 3,  # 3 ghosts
            ticket_created_at=now - timedelta(days=i * 10),
            org_id=test_org.id,
        )
        async_session.add(t)

    # Building 2: no tickets → neutral
    await async_session.flush()
    return {"b1": b1, "b2": b2}


@pytest.mark.asyncio
async def test_predict_building_with_data(async_session, test_org, risk_data):
    result = await predict_building_risk(async_session, risk_data["b1"].id)
    assert result["predicted_risk"] > 0
    assert result["trajectory"] in ("rising", "stable", "declining")
    assert 0 <= result["confidence"] <= 1.0


@pytest.mark.asyncio
async def test_predict_building_empty(async_session, test_org, risk_data):
    result = await predict_building_risk(async_session, risk_data["b2"].id)
    assert result["predicted_risk"] == 0.0
    assert result["trajectory"] == "stable"
    assert result["confidence"] == 0.0


@pytest.mark.asyncio
async def test_predict_portfolio(async_session, test_org, risk_data):
    result = await predict_portfolio_risk(async_session, test_org.id)
    assert len(result["buildings"]) == 2
    assert "portfolio_avg_predicted_risk" in result
    assert "buildings_rising" in result


@pytest.mark.asyncio
async def test_risk_prediction_endpoint(auth_client: AsyncClient, risk_data):
    resp = await auth_client.get("/api/v1/dashboard/risk-prediction")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["buildings"]) == 2
    assert "portfolio_avg_predicted_risk" in data


@pytest.mark.asyncio
async def test_risk_prediction_viewer_forbidden(
    async_session, test_org, viewer_user, make_auth_client, risk_data
):
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/dashboard/risk-prediction")
    assert resp.status_code == 403


# --- New tests: evidence gap, riser contamination, persistence, triggers ---


@pytest_asyncio.fixture
async def evidence_gap_data(async_session: AsyncSession, test_org):
    """Building with LEGAL_MOLD tickets and no inspections → evidence gap."""
    now = datetime.utcnow()

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b30"),
        erp_id="B-EVGAP-001",
        address="Evidence Gap St 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # 3 LEGAL_MOLD tickets, no inspections → evidence gap should be high
    tickets = []
    for i in range(3):
        t = Ticket(
            building_id=building.id,
            raw_text=f"Mold ticket {i}",
            description_clean=f"Mold ticket {i}",
            category="LEGAL_MOLD",
            status=TicketStatus.DETECTED,
            is_ghost=False,
            ticket_created_at=now - timedelta(days=i * 10),
            org_id=test_org.id,
        )
        async_session.add(t)
        tickets.append(t)

    await async_session.flush()
    return {"building": building, "tickets": tickets}


@pytest.mark.asyncio
async def test_evidence_gap_increases_risk(async_session, test_org, evidence_gap_data):
    """Building with LEGAL_MOLD tickets and no inspections has evidence_gap > 0."""
    building = evidence_gap_data["building"]
    result = await predict_building_risk(async_session, building.id)

    assert result["factor_breakdown"]["evidence_gap"] > 0
    assert "evidence_gaps" in result["contributing_factors"]


@pytest_asyncio.fixture
async def evidence_complete_data(async_session: AsyncSession, test_org):
    """Building with well-inspected LEGAL_MOLD ticket → low evidence gap."""
    now = datetime.utcnow()

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b31"),
        erp_id="B-EVCOMP-001",
        address="Evidence Complete St 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    ticket = Ticket(
        building_id=building.id,
        raw_text="Schimmelbildung im Schlafzimmer",
        description_clean="Schimmelbildung im Schlafzimmer",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        is_ghost=False,
        ticket_created_at=now - timedelta(days=30),
        org_id=test_org.id,
    )
    async_session.add(ticket)
    await async_session.flush()

    # Inspection with moisture, GPS, and tenant statement
    # Note: photo_urls uses ARRAY which can't bind lists in SQLite — use None
    inspection = Inspection(
        ticket_id=ticket.id,
        metadata_={"moisture_readings": [{"zone": "wall_a", "value": 72}]},
        notes="Mieter berichtet seit 3 Wochen Schimmelbildung",
        latitude=52.52,
        longitude=13.405,
        geotag_accuracy=5.0,
        photo_urls=None,
        org_id=test_org.id,
    )
    async_session.add(inspection)
    await async_session.flush()

    return {"building": building, "ticket": ticket}


@pytest.mark.asyncio
async def test_evidence_complete_low_gap(async_session, test_org, evidence_complete_data):
    """Building with fully inspected LEGAL_MOLD ticket has low evidence gap."""
    building = evidence_complete_data["building"]
    result = await predict_building_risk(async_session, building.id)

    # With full evidence, gap should be low (0 or near 0)
    assert result["factor_breakdown"]["evidence_gap"] < 0.5
    assert "evidence_gaps" not in result["contributing_factors"]


@pytest_asyncio.fixture
async def riser_data(async_session: AsyncSession, test_org):
    """Tickets on same riser (position) — one active, one resolved."""
    now = datetime.utcnow()

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b32"),
        erp_id="B-RISER-001",
        address="Riser Test St 1",
        floor_count=5,
        units_per_floor=4,
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Same riser (position 1): active ticket on floor 2, resolved ticket on floor 3
    t_active = Ticket(
        building_id=building.id,
        raw_text="Active ticket on riser",
        description_clean="Active ticket on riser",
        category="MEP_PLUMBING",
        status=TicketStatus.DETECTED,
        is_ghost=False,
        unit_id="201",  # floor 2, position 1
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
    )
    t_resolved = Ticket(
        building_id=building.id,
        raw_text="Resolved ticket on riser",
        description_clean="Resolved ticket on riser",
        category="MEP_PLUMBING",
        status=TicketStatus.RESOLVED,
        is_ghost=False,
        unit_id="301",  # floor 3, position 1 (same riser)
        ticket_created_at=now - timedelta(days=30),
        org_id=test_org.id,
    )
    async_session.add(t_active)
    async_session.add(t_resolved)
    await async_session.flush()

    return {"building": building, "tickets": [t_active, t_resolved]}


@pytest.mark.asyncio
async def test_riser_contamination_basic(async_session, test_org, riser_data):
    """Tickets on same riser with one active and one resolved → contamination > 0."""
    building = riser_data["building"]
    result = await predict_building_risk(async_session, building.id)

    assert result["factor_breakdown"]["riser_contamination"] > 0


@pytest.mark.asyncio
async def test_riser_contamination_no_overlap(async_session, test_org):
    """Active tickets on different risers from resolved → contamination == 0."""
    now = datetime.utcnow()

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b33"),
        erp_id="B-RISER-002",
        address="Riser No Overlap St 1",
        floor_count=5,
        units_per_floor=4,
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    # Active on position 1, resolved on position 2 — no overlap
    t_active = Ticket(
        building_id=building.id,
        raw_text="Active on riser 1",
        description_clean="Active on riser 1",
        category="MEP_PLUMBING",
        status=TicketStatus.DETECTED,
        is_ghost=False,
        unit_id="201",  # floor 2, position 1
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
    )
    t_resolved = Ticket(
        building_id=building.id,
        raw_text="Resolved on riser 2",
        description_clean="Resolved on riser 2",
        category="MEP_PLUMBING",
        status=TicketStatus.RESOLVED,
        is_ghost=False,
        unit_id="302",  # floor 3, position 2 (different riser)
        ticket_created_at=now - timedelta(days=30),
        org_id=test_org.id,
    )
    async_session.add(t_active)
    async_session.add(t_resolved)
    await async_session.flush()

    result = await predict_building_risk(async_session, building.id)
    assert result["factor_breakdown"]["riser_contamination"] == 0.0


@pytest.mark.asyncio
async def test_riser_contamination_no_units(async_session, test_org):
    """Tickets without unit_id → contamination == 0."""
    now = datetime.utcnow()

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b34"),
        erp_id="B-RISER-003",
        address="Riser No Units St 1",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()

    t = Ticket(
        building_id=building.id,
        raw_text="No unit ticket",
        description_clean="No unit ticket",
        category="MEP_PLUMBING",
        status=TicketStatus.DETECTED,
        is_ghost=False,
        unit_id=None,
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()

    result = await predict_building_risk(async_session, building.id)
    assert result["factor_breakdown"]["riser_contamination"] == 0.0


@pytest.mark.asyncio
async def test_refresh_building_risk_persists(async_session, test_org, risk_data):
    """refresh_building_risk() writes to Building.risk_score column."""
    building = risk_data["b1"]
    original_score = building.risk_score

    result = await refresh_building_risk(async_session, building.id)

    # Refresh from DB to get persisted value
    await async_session.refresh(building)
    new_score = building.risk_score

    # The score should be set to predicted_risk * 100
    expected = round(result["predicted_risk"] * 100, 1)
    assert new_score == expected
    # With tickets present, risk should be non-zero
    assert new_score > 0


@pytest.mark.asyncio
async def test_refresh_org_building_risks(async_session, test_org, risk_data):
    """refresh_org_building_risks updates all buildings in org."""
    count = await refresh_org_building_risks(async_session, test_org.id)
    assert count == 2  # b1 and b2

    # Verify b1 got a non-zero score (it has tickets)
    await async_session.refresh(risk_data["b1"])
    assert risk_data["b1"].risk_score > 0

    # b2 has no tickets, risk_score should be 0
    await async_session.refresh(risk_data["b2"])
    assert risk_data["b2"].risk_score == 0.0


@pytest.mark.asyncio
async def test_factor_breakdown_present(async_session, test_org, risk_data):
    """predict_building_risk() returns factor_breakdown dict with all 6 keys."""
    result = await predict_building_risk(async_session, risk_data["b1"].id)

    assert "factor_breakdown" in result
    breakdown = result["factor_breakdown"]
    expected_keys = {"frequency", "ghost_rate", "severity", "evidence_gap", "riser_contamination", "recency"}
    assert set(breakdown.keys()) == expected_keys
    # All values should be floats in [0, 1]
    for key, value in breakdown.items():
        assert isinstance(value, float), f"{key} is not float"
        assert 0.0 <= value <= 1.0, f"{key}={value} out of range"


@pytest.mark.asyncio
async def test_factor_breakdown_empty_building(async_session, test_org, risk_data):
    """Empty building returns zeroed factor_breakdown."""
    result = await predict_building_risk(async_session, risk_data["b2"].id)
    breakdown = result["factor_breakdown"]
    for value in breakdown.values():
        assert value == 0.0


@pytest.mark.asyncio
async def test_status_change_updates_risk(
    async_session, test_org, test_user, make_auth_client, risk_data,
):
    """PATCH /tickets/{id}/status recalculates building risk."""
    building = risk_data["b1"]

    # Get a ticket from the building
    from sqlalchemy import select
    from src.models.ticket import Ticket
    result = await async_session.execute(
        select(Ticket).where(Ticket.building_id == building.id).limit(1)
    )
    ticket = result.scalar_one()

    # Move ticket to INSPECTED first (valid transition: DETECTED→ASSIGNED→INSPECTED)
    ticket.status = TicketStatus.INSPECTED
    # Set the building risk_score to a known value
    building.risk_score = 0.0
    await async_session.flush()

    client = await make_auth_client(test_user)
    resp = await client.patch(
        f"/api/v1/tickets/{ticket.id}/status",
        params={"status": "resolved"},
    )
    assert resp.status_code == 200

    # Building risk should have been recalculated (non-zero with other tickets present)
    await async_session.refresh(building)
    assert building.risk_score > 0


@pytest.mark.asyncio
async def test_inspection_updates_risk(
    async_session, test_org, inspector_user, make_auth_client, risk_data,
):
    """POST /inspections/json recalculates building risk."""
    building = risk_data["b1"]

    # Get a ticket from the building
    from sqlalchemy import select
    from src.models.ticket import Ticket
    result = await async_session.execute(
        select(Ticket).where(Ticket.building_id == building.id).limit(1)
    )
    ticket = result.scalar_one()

    # Set risk_score to 0 so we can verify it changes
    building.risk_score = 0.0
    await async_session.flush()

    client = await make_auth_client(inspector_user)
    resp = await client.post(
        "/api/v1/inspections/json",
        json={
            "ticket_id": str(ticket.id),
            "notes": "Test inspection",
        },
    )
    assert resp.status_code == 200

    # Building risk should have been recalculated
    await async_session.refresh(building)
    assert building.risk_score > 0
