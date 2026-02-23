"""Tests for buildings API endpoints."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.endpoints.buildings import get_risk_level
from src.utils.unit_parser import parse_unit_position
from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.user import User, UserRole


class TestParseUnitPosition:
    """Tests for unit position parsing."""

    def test_numeric_format_101(self):
        """Test parsing 101 as floor 1, position 1."""
        floor, pos = parse_unit_position("101", 5, 4)
        assert floor == 1
        assert pos == 1

    def test_numeric_format_305(self):
        """Test parsing 305 as floor 3, position 5."""
        floor, pos = parse_unit_position("305", 5, 4)
        assert floor == 3
        assert pos == 5

    def test_ground_floor_eg(self):
        """Test parsing EG-02 as floor 0, position 2."""
        floor, pos = parse_unit_position("EG-02", 5, 4)
        assert floor == 0
        assert pos == 2

    def test_basement_b1(self):
        """Test parsing B1-01 as floor -1, position 1."""
        floor, pos = parse_unit_position("B1-01", 5, 4)
        assert floor == -1
        assert pos == 1

    def test_dot_notation(self):
        """Test parsing 2.3 as floor 2, position 3."""
        floor, pos = parse_unit_position("2.3", 5, 4)
        assert floor == 2
        assert pos == 3

    def test_empty_string(self):
        """Test empty string returns 0, 0."""
        floor, pos = parse_unit_position("", 5, 4)
        assert floor == 0
        assert pos == 0

    def test_none_value(self):
        """Test None value returns 0, 0."""
        floor, pos = parse_unit_position(None, 5, 4)
        assert floor == 0
        assert pos == 0


class TestGetRiskLevel:
    """Tests for risk level calculation."""

    def test_critical_high_priority(self):
        """Test critical level for high priority."""
        level = get_risk_level(100, 1, False)
        assert level == "critical"

    def test_critical_ghost_multiple(self):
        """Test critical level for ghost with 3+ tickets."""
        level = get_risk_level(50, 3, True)
        assert level == "critical"

    def test_high_medium_priority(self):
        """Test high level for medium-high priority."""
        level = get_risk_level(70, 1, False)
        assert level == "high"

    def test_high_ghost_with_two(self):
        """Test high level for ghost with 2 tickets."""
        level = get_risk_level(30, 2, True)
        assert level == "high"

    def test_medium_multiple_tickets(self):
        """Test medium level for 2+ tickets."""
        level = get_risk_level(20, 2, False)
        assert level == "medium"

    def test_low_single_ticket(self):
        """Test low level for single low priority ticket."""
        level = get_risk_level(10, 1, False)
        assert level == "low"


# --- Caretaker building scoping tests ---


@pytest_asyncio.fixture
async def scoped_buildings(async_session: AsyncSession, test_org, inspector_user):
    """Create two buildings, assign only one to the caretaker user."""
    org_id = test_org.id

    assigned_building = Building(
        id=uuid.uuid4(),
        erp_id="SCOPE-001",
        address="Assigned Str. 1, 10115 Berlin",
        risk_score=30.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    unassigned_building = Building(
        id=uuid.uuid4(),
        erp_id="SCOPE-002",
        address="Unassigned Str. 2, 10115 Berlin",
        risk_score=60.0,
        latitude=52.53,
        longitude=13.41,
        org_id=org_id,
    )
    async_session.add_all([assigned_building, unassigned_building])
    await async_session.flush()

    # Assign only the first building to the caretaker
    assignment = BuildingAssignment(
        building_id=assigned_building.id,
        user_id=inspector_user.id,
        org_id=org_id,
    )
    async_session.add(assignment)
    await async_session.flush()
    await async_session.commit()

    return {
        "assigned": assigned_building,
        "unassigned": unassigned_building,
    }


class TestCaretakerBuildingScoping:
    """Caretakers should only see buildings they are assigned to."""

    @pytest.mark.asyncio
    async def test_caretaker_list_only_assigned(
        self, make_auth_client, inspector_user, scoped_buildings
    ):
        """GET /buildings returns only assigned buildings for caretakers."""
        client = await make_auth_client(inspector_user)
        response = await client.get("/api/v1/buildings")
        assert response.status_code == 200
        data = response.json()
        addresses = [b["address"] for b in data["items"]]
        assert "Assigned Str. 1, 10115 Berlin" in addresses
        assert "Unassigned Str. 2, 10115 Berlin" not in addresses
        assert data["total"] == 1

    @pytest.mark.asyncio
    async def test_caretaker_get_assigned_building(
        self, make_auth_client, inspector_user, scoped_buildings
    ):
        """GET /buildings/{id} succeeds for assigned building."""
        client = await make_auth_client(inspector_user)
        building_id = str(scoped_buildings["assigned"].id)
        response = await client.get(f"/api/v1/buildings/{building_id}")
        assert response.status_code == 200
        assert response.json()["erp_id"] == "SCOPE-001"

    @pytest.mark.asyncio
    async def test_caretaker_cannot_get_unassigned_building(
        self, make_auth_client, inspector_user, scoped_buildings
    ):
        """GET /buildings/{id} returns 404 for unassigned building."""
        client = await make_auth_client(inspector_user)
        building_id = str(scoped_buildings["unassigned"].id)
        response = await client.get(f"/api/v1/buildings/{building_id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_caretaker_heatmap_unassigned_404(
        self, make_auth_client, inspector_user, scoped_buildings
    ):
        """GET /buildings/{id}/heatmap returns 404 for unassigned building."""
        client = await make_auth_client(inspector_user)
        building_id = str(scoped_buildings["unassigned"].id)
        response = await client.get(f"/api/v1/buildings/{building_id}/heatmap")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_pm_sees_all_buildings(
        self, make_auth_client, manager_user, scoped_buildings
    ):
        """GET /buildings returns all buildings for PM role."""
        client = await make_auth_client(manager_user)
        response = await client.get("/api/v1/buildings")
        assert response.status_code == 200
        data = response.json()
        addresses = [b["address"] for b in data["items"]]
        assert "Assigned Str. 1, 10115 Berlin" in addresses
        assert "Unassigned Str. 2, 10115 Berlin" in addresses
