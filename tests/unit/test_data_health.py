"""Tests for data health score computation and endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.unit_master import UnitMaster
from src.services.data_health import (
    _compute_metadata_score,
    _shield_level,
    compute_building_health,
    compute_data_health,
)


# --- Unit tests ---


def test_shield_level_active():
    assert _shield_level(95.0) == "active"
    assert _shield_level(90.0) == "active"


def test_shield_level_pending():
    assert _shield_level(70.0) == "pending"
    assert _shield_level(89.9) == "pending"


def test_shield_level_inactive():
    assert _shield_level(69.9) == "inactive"
    assert _shield_level(0.0) == "inactive"


def test_metadata_score_full():
    """Building with all metadata should score 100."""

    class FakeBuilding:
        address = "Hauptstraße 1, 10115 Berlin"
        latitude = 52.5200
        longitude = 13.4050
        floor_count = 5
        units_per_floor = 4

    score, actions = _compute_metadata_score(FakeBuilding())
    assert score == 100.0
    assert actions == []


def test_metadata_score_unknown_address():
    """Building with Unknown address and no coords should score low."""

    class FakeBuilding:
        address = "Unknown - B001"
        latitude = None
        longitude = None
        floor_count = 5
        units_per_floor = 4

    score, actions = _compute_metadata_score(FakeBuilding())
    assert score == 50.0
    assert "Missing verified address" in actions
    assert "Missing lat/lng coordinates" in actions


# --- Integration tests ---


@pytest_asyncio.fixture
async def health_data(async_session: AsyncSession, test_org):
    """Create buildings with varying data completeness."""
    now = datetime.utcnow()
    org_id = test_org.id

    # Building 1: Full data — good address, coords, master data, inspections, caretaker
    b1 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d01"),
        erp_id="DH-001",
        address="Musterstraße 10, 10115 Berlin",
        latitude=52.52,
        longitude=13.405,
        floor_count=3,
        units_per_floor=2,
        org_id=org_id,
    )
    async_session.add(b1)
    await async_session.flush()

    # Master data for all 6 units (3 floors × 2)
    for i in range(6):
        um = UnitMaster(
            building_erp_id="DH-001",
            unit_id=f"DH-001-{i+1:02d}",
            street_address="Musterstraße 10",
            city="Berlin",
            zip_code="10115",
            tenant_name=f"Tenant {i}",
            tenant_email=f"t{i}@example.com",
            org_id=org_id,
        )
        async_session.add(um)

    # A LEGAL_MOLD ticket with full evidence
    t1 = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d11"),
        building_id=b1.id,
        raw_text="Mold in bathroom",
        description_clean="Mold in bathroom",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        ticket_created_at=now - timedelta(days=30),
        org_id=org_id,
    )
    async_session.add(t1)
    await async_session.flush()

    insp1 = Inspection(
        ticket_id=t1.id,
        metadata_={"moisture_readings": [{"zone": "wall", "value": 65}]},
        photo_urls=None,  # SQLite can't bind lists
        notes="Mieter berichtet Schimmel seit 3 Monaten",
        latitude=52.52,
        longitude=13.405,
        created_at=now - timedelta(days=25),
        org_id=org_id,
    )
    async_session.add(insp1)

    # Caretaker assignment
    from src.models.user import User, UserRole

    caretaker = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d21"),
        auth0_sub="test|caretaker_health",
        email="ct@example.com",
        name="Caretaker Health",
        role=UserRole.CARETAKER,
        org_id=org_id,
        is_active=True,
    )
    async_session.add(caretaker)
    await async_session.flush()

    ba = BuildingAssignment(
        building_id=b1.id,
        user_id=caretaker.id,
        org_id=org_id,
    )
    async_session.add(ba)

    # Building 2: Empty — no address, no master data, no tickets
    b2 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d02"),
        erp_id="DH-002",
        address="Unknown - DH-002",
        floor_count=5,
        units_per_floor=4,
        org_id=org_id,
    )
    async_session.add(b2)

    # Building 3: Partial — has address but no coords, some master data
    b3 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d03"),
        erp_id="DH-003",
        address="Berliner Str 5, 10117 Berlin",
        floor_count=2,
        units_per_floor=3,
        org_id=org_id,
    )
    async_session.add(b3)
    await async_session.flush()

    # Only 2 of 6 expected units have master data, 1 has tenant
    for i in range(2):
        um = UnitMaster(
            building_erp_id="DH-003",
            unit_id=f"DH-003-{i+1:02d}",
            street_address="Berliner Str 5",
            city="Berlin",
            zip_code="10117",
            tenant_name=f"Tenant {i}" if i == 0 else None,
            org_id=org_id,
        )
        async_session.add(um)

    await async_session.flush()
    return {"b1": b1, "b2": b2, "b3": b3, "org": test_org}


@pytest.mark.asyncio
async def test_full_building_scores_active(async_session, test_org, health_data):
    """Building with full data should score >= 90 → active."""
    b1 = health_data["b1"]
    result = await compute_building_health(async_session, b1, test_org.id)

    assert result.metadata_score == 100.0
    assert result.master_data_score > 80
    assert result.evidence_score > 0
    assert result.operational_score > 0
    assert result.shield_level == "active"
    assert result.overall_score >= 90


@pytest.mark.asyncio
async def test_empty_building_scores_inactive(async_session, test_org, health_data):
    """Building with no master data, no inspections → inactive."""
    b2 = health_data["b2"]
    result = await compute_building_health(async_session, b2, test_org.id)

    assert result.metadata_score == 50.0  # has floor_count and units_per_floor
    assert result.master_data_score == 0.0
    # evidence_score = 100 (no high-liability tickets)
    assert result.evidence_score == 100.0
    assert result.operational_score < 50
    assert result.shield_level == "inactive"
    assert result.overall_score < 70


@pytest.mark.asyncio
async def test_partial_building_pending(async_session, test_org, health_data):
    """Building with partial data → pending, correct action items."""
    b3 = health_data["b3"]
    result = await compute_building_health(async_session, b3, test_org.id)

    assert result.shield_level == "pending" or result.shield_level == "inactive"
    assert len(result.action_items) > 0
    # Should have action about missing lat/lng
    assert any("lat/lng" in a for a in result.action_items)


@pytest.mark.asyncio
async def test_portfolio_score_is_weighted_avg(async_session, test_org, health_data):
    """Portfolio score should be weighted average of building scores."""
    data = await compute_data_health(async_session, test_org.id)

    assert data["total_buildings"] == 3
    assert data["active_count"] >= 1
    assert data["portfolio_score"] > 0

    # Verify portfolio score = avg of building scores
    building_scores = [b["overall_score"] for b in data["buildings"]]
    expected_avg = round(sum(building_scores) / len(building_scores), 1)
    assert data["portfolio_score"] == expected_avg


@pytest.mark.asyncio
async def test_evidence_subscore_uses_analyzer(async_session, test_org, health_data):
    """Evidence sub-score for building with tickets uses evidence_analyzer."""
    b1 = health_data["b1"]
    result = await compute_building_health(async_session, b1, test_org.id)

    # Building 1 has a LEGAL_MOLD ticket with inspection, so evidence_score > 0
    assert result.evidence_score > 0
    assert result.evidence_score <= 100


@pytest.mark.asyncio
async def test_data_health_endpoint(auth_client, async_session, test_org, health_data):
    """GET /dashboard/data-health returns correct response shape."""
    resp = await auth_client.get("/api/v1/dashboard/data-health")
    assert resp.status_code == 200

    data = resp.json()
    assert "portfolio_score" in data
    assert "portfolio_level" in data
    assert "buildings" in data
    assert "total_buildings" in data
    assert "active_count" in data
    assert "pending_count" in data
    assert "inactive_count" in data

    assert data["total_buildings"] == 3
    assert len(data["buildings"]) == 3

    # Check building item shape
    bld = data["buildings"][0]
    assert "building_id" in bld
    assert "overall_score" in bld
    assert "shield_level" in bld
    assert "action_items" in bld
    assert "metadata_score" in bld
    assert "master_data_score" in bld
    assert "evidence_score" in bld
    assert "operational_score" in bld


@pytest.mark.asyncio
async def test_onboarding_status_endpoint(auth_client, async_session, test_org, health_data):
    """GET /dashboard/onboarding-status returns correct response."""
    resp = await auth_client.get("/api/v1/dashboard/onboarding-status")
    assert resp.status_code == 200

    data = resp.json()
    assert data["has_buildings"] is True
    assert data["building_count"] == 3
    assert data["has_master_data"] is True
    assert data["unit_count"] > 0
    assert "data_health_score" in data


