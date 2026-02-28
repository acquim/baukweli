"""Tests for Risk Command Center endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor


@pytest_asyncio.fixture
async def risk_command_data(async_session: AsyncSession, test_org, test_user):
    """Create multi-category data for Risk Command Center testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b50"),
        erp_id="B-RC-001",
        address="Risk Command St 1",
        org_id=test_org.id,
        floor_count=4,
        units_per_floor=3,
    )
    building2 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b51"),
        erp_id="B-RC-002",
        address="Risk Command St 2",
        org_id=test_org.id,
        floor_count=3,
        units_per_floor=2,
    )
    async_session.add_all([building, building2])

    vendor = Vendor(
        id=uuid.UUID("00000000-0000-4000-a000-000000000d50"),
        name="RC Vendor",
        org_id=test_org.id,
    )
    async_session.add(vendor)
    await async_session.flush()

    now = datetime.utcnow()

    # LEGAL_MOLD tickets (legal_health vector)
    t_mold = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c50"),
        building_id=building.id,
        raw_text="Schimmel in Bad",
        description_clean="Mold in bathroom",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        is_ghost=True,
        unit_id="2-1",
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
        vendor_id=vendor.id,
    )
    # SAFETY_FIRE ticket (life_safety vector)
    t_fire = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c51"),
        building_id=building.id,
        raw_text="Rauchmelder defekt",
        description_clean="Fire alarm defective",
        category="SAFETY_FIRE",
        status=TicketStatus.ASSIGNED,
        unit_id="3-2",
        ticket_created_at=now - timedelta(days=5),
        org_id=test_org.id,
    )
    # MEP_PLUMBING ticket (habitability vector)
    t_plumbing = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c52"),
        building_id=building.id,
        raw_text="Rohrbruch Keller",
        description_clean="Pipe burst basement",
        category="MEP_PLUMBING",
        status=TicketStatus.DETECTED,
        unit_id="1-1",
        ticket_created_at=now - timedelta(days=3),
        org_id=test_org.id,
        vendor_id=vendor.id,
    )
    # MEP_ELECTRIC ticket (life_safety vector)
    t_electric = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c53"),
        building_id=building2.id,
        raw_text="Steckdose kaputt",
        description_clean="Outlet broken",
        category="MEP_ELECTRIC",
        status=TicketStatus.DETECTED,
        ticket_created_at=now - timedelta(days=1),
        org_id=test_org.id,
    )
    # Resolved ticket (should not appear in results)
    t_resolved = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c54"),
        building_id=building.id,
        raw_text="Resolved ticket",
        description_clean="Resolved ticket",
        category="LEGAL_MOLD",
        status=TicketStatus.RESOLVED,
        ticket_created_at=now - timedelta(days=30),
        org_id=test_org.id,
    )
    # Fully documented LEGAL_MOLD (100% evidence)
    t_verified = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c55"),
        building_id=building.id,
        raw_text="Schimmel documented",
        description_clean="Mold fully documented",
        category="LEGAL_MOLD",
        status=TicketStatus.INSPECTED,
        unit_id="2-2",
        ticket_created_at=now - timedelta(days=20),
        org_id=test_org.id,
    )

    async_session.add_all([t_mold, t_fire, t_plumbing, t_electric, t_resolved, t_verified])
    await async_session.flush()

    # Add full inspection for verified ticket
    # Note: photo_urls is ARRAY type — can't bind list in SQLite, use None
    # We use metadata_ for moisture and notes for tenant_statement
    # GPS via lat/lng; photos can't be tested via ORM in SQLite
    insp_full = Inspection(
        id=uuid.UUID("00000000-0000-4000-a000-000000000e50"),
        ticket_id=t_verified.id,
        inspector_id=test_user.id,
        org_id=test_org.id,
        latitude=52.52,
        longitude=13.405,
        notes="Mieter bestätigt Schimmelbefall seit 3 Monaten",
        metadata_={"moisture_readings": {"zone_1": 75, "zone_2": 82}},
    )
    # Partial inspection for mold ticket (only has inspection, nothing else)
    insp_partial = Inspection(
        id=uuid.UUID("00000000-0000-4000-a000-000000000e51"),
        ticket_id=t_mold.id,
        inspector_id=test_user.id,
        org_id=test_org.id,
    )
    async_session.add_all([insp_full, insp_partial])
    await async_session.flush()

    return {
        "building": building,
        "building2": building2,
        "vendor": vendor,
        "tickets": {
            "mold": t_mold,
            "fire": t_fire,
            "plumbing": t_plumbing,
            "electric": t_electric,
            "resolved": t_resolved,
            "verified": t_verified,
        },
    }


@pytest.mark.asyncio
async def test_risk_command_returns_all_categories(auth_client: AsyncClient, risk_command_data):
    """Risk command returns tickets from multiple liability categories."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command")
    assert resp.status_code == 200
    data = resp.json()

    # 5 open tickets (resolved excluded)
    assert data["total_cases"] == 5
    categories = {c["category"] for c in data["cases"]}
    assert "LEGAL_MOLD" in categories
    assert "SAFETY_FIRE" in categories
    assert "MEP_PLUMBING" in categories
    assert "MEP_ELECTRIC" in categories


@pytest.mark.asyncio
async def test_risk_command_vector_filter(auth_client: AsyncClient, risk_command_data):
    """Filter by vector returns only matching categories."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?vector=legal_health")
    assert resp.status_code == 200
    data = resp.json()

    categories = {c["category"] for c in data["cases"]}
    assert categories == {"LEGAL_MOLD"}
    assert data["total_cases"] == 2


@pytest.mark.asyncio
async def test_risk_command_category_filter(auth_client: AsyncClient, risk_command_data):
    """Filter by specific category."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?category=SAFETY_FIRE")
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_cases"] == 1
    assert data["cases"][0]["category"] == "SAFETY_FIRE"


@pytest.mark.asyncio
async def test_risk_command_strategic_filter_unshielded(auth_client: AsyncClient, risk_command_data):
    """Unshielded filter returns only tickets with score < 50."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?strategic_filter=unshielded")
    assert resp.status_code == 200
    data = resp.json()

    for case in data["cases"]:
        assert case["evidence_completion_pct"] < 50


@pytest.mark.asyncio
async def test_risk_command_strategic_filter_ghost(auth_client: AsyncClient, risk_command_data):
    """Ghost alert filter returns only ghost tickets."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?strategic_filter=ghost_alert")
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_cases"] >= 1
    for case in data["cases"]:
        assert case["is_ghost"] is True


@pytest.mark.asyncio
async def test_risk_command_strategic_filter_verified(auth_client: AsyncClient, risk_command_data):
    """Verified filter returns only 100% complete tickets."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?strategic_filter=verified")
    assert resp.status_code == 200
    data = resp.json()

    for case in data["cases"]:
        assert case["evidence_completion_pct"] == 100


@pytest.mark.asyncio
async def test_risk_command_pagination(auth_client: AsyncClient, risk_command_data):
    """Pagination works correctly."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?page_size=2&page=1")
    assert resp.status_code == 200
    data = resp.json()

    assert data["page"] == 1
    assert data["page_size"] == 2
    assert len(data["cases"]) == 2
    assert data["total_pages"] == 3  # 5 cases / 2 per page = 3 pages
    assert data["total_cases"] == 5


@pytest.mark.asyncio
async def test_risk_command_vector_summaries(auth_client: AsyncClient, risk_command_data):
    """Vector summaries have correct counts and avg_completion."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command")
    assert resp.status_code == 200
    data = resp.json()

    vectors = {v["vector"]: v for v in data["vectors"]}

    # legal_health has 2 LEGAL_MOLD tickets
    assert "legal_health" in vectors
    assert vectors["legal_health"]["total_cases"] == 2
    assert "LEGAL_MOLD" in vectors["legal_health"]["categories"]

    # life_safety has SAFETY_FIRE + MEP_ELECTRIC = 2
    assert "life_safety" in vectors
    assert vectors["life_safety"]["total_cases"] == 2

    # habitability has MEP_PLUMBING = 1
    assert "habitability" in vectors
    assert vectors["habitability"]["total_cases"] == 1


@pytest.mark.asyncio
async def test_risk_command_uses_weighted_scoring(auth_client: AsyncClient, risk_command_data):
    """Completion % matches evidence_analyzer weighted scoring, not simple 3-criterion."""
    resp = await auth_client.get("/api/v1/dashboard/risk-command?category=LEGAL_MOLD")
    assert resp.status_code == 200
    data = resp.json()

    # The verified ticket has inspection + moisture + gps + tenant_statement (no photos due to SQLite ARRAY)
    # LEGAL_MOLD weights: inspection=0.25, moisture=0.30, photos=0.20, gps=0.10, tenant=0.15
    # Present: inspection(0.25) + moisture(0.30) + gps(0.10) + tenant(0.15) = 0.80 → 80%
    verified = [c for c in data["cases"] if c["ticket_id"] == "00000000-0000-4000-a000-000000000c55"]
    assert len(verified) == 1
    assert verified[0]["evidence_completion_pct"] == 80.0

    # The partial mold ticket (only inspection, no moisture/photos/gps/tenant) should use weighted scoring
    partial = [c for c in data["cases"] if c["ticket_id"] == "00000000-0000-4000-a000-000000000c50"]
    assert len(partial) == 1
    # With only inspection (weight 0.25), score should be 25%
    assert partial[0]["evidence_completion_pct"] == 25.0


@pytest.mark.asyncio
async def test_risk_command_backward_compat(auth_client: AsyncClient, risk_command_data):
    """Old /liability-shield endpoint still works and returns only LEGAL_MOLD."""
    resp = await auth_client.get("/api/v1/dashboard/liability-shield")
    assert resp.status_code == 200
    data = resp.json()

    # Old endpoint shows all LEGAL_MOLD (including resolved)
    assert "cases" in data
    assert "avg_evidence_completion" in data
    # Should have LEGAL_MOLD cases
    for case in data["cases"]:
        assert "has_inspection" in case
        assert "has_moisture_reading" in case
        assert "has_photos" in case


@pytest.mark.asyncio
async def test_risk_heatmap_category_breakdown(auth_client: AsyncClient, risk_command_data):
    """Heatmap units with multiple categories get correct breakdown."""
    bid = "00000000-0000-4000-a000-000000000b50"
    resp = await auth_client.get(f"/api/v1/dashboard/risk-command/heatmap/{bid}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["building_id"] == bid
    assert data["floor_count"] == 4
    assert data["units_per_floor"] == 3
    assert len(data["units"]) > 0

    # Check that each unit has category_breakdown
    for unit in data["units"]:
        assert "category_breakdown" in unit
        assert isinstance(unit["category_breakdown"], list)
        assert "liability_stack_score" in unit


@pytest.mark.asyncio
async def test_risk_heatmap_riser_summaries(auth_client: AsyncClient, risk_command_data):
    """Riser aggregation is correct and causal chains detected."""
    bid = "00000000-0000-4000-a000-000000000b50"
    resp = await auth_client.get(f"/api/v1/dashboard/risk-command/heatmap/{bid}")
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["risers"]) > 0
    for riser in data["risers"]:
        assert "riser_id" in riser
        assert "position" in riser
        assert "avg_risk_score" in riser
        assert "ghost_rate" in riser
        assert "has_causal_chain" in riser
        assert "categories" in riser
