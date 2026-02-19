"""Tests for building-caretaker assignment endpoints."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.user import User, UserRole


@pytest_asyncio.fixture
async def assignment_data(async_session: AsyncSession, test_org):
    """Seed test data for building assignment tests."""
    org_id = test_org.id

    building = Building(
        id=uuid.uuid4(),
        erp_id="ASSIGN-001",
        address="Zuordnungsstraße 1, 10115 Berlin",
        risk_score=40.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    async_session.add(building)

    caretaker_a = User(
        id=uuid.uuid4(),
        auth0_sub=f"auth0|caretaker_a_{uuid.uuid4().hex[:8]}",
        email="anna@example.de",
        name="Anna Schmidt",
        role=UserRole.CARETAKER,
        org_id=org_id,
        is_active=True,
    )
    caretaker_b = User(
        id=uuid.uuid4(),
        auth0_sub=f"auth0|caretaker_b_{uuid.uuid4().hex[:8]}",
        email="boris@example.de",
        name="Boris Weber",
        role=UserRole.CARETAKER,
        org_id=org_id,
        is_active=True,
    )
    async_session.add_all([caretaker_a, caretaker_b])
    await async_session.flush()
    await async_session.commit()

    return {
        "building": building,
        "caretaker_a": caretaker_a,
        "caretaker_b": caretaker_b,
    }


class TestBuildingAssignments:
    """Tests for building-caretaker assignment endpoints."""

    @pytest.mark.asyncio
    async def test_assign_caretakers_to_building(self, auth_client, assignment_data):
        """PUT replaces assignments for a building."""
        building_id = str(assignment_data["building"].id)
        caretaker_a_id = str(assignment_data["caretaker_a"].id)
        caretaker_b_id = str(assignment_data["caretaker_b"].id)

        # Assign both caretakers
        response = await auth_client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_a_id, caretaker_b_id]},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["caretakers"]) == 2
        names = {c["name"] for c in data["caretakers"]}
        assert names == {"Anna Schmidt", "Boris Weber"}

        # Replace with just one caretaker
        response = await auth_client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_a_id]},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["caretakers"]) == 1
        assert data["caretakers"][0]["name"] == "Anna Schmidt"

    @pytest.mark.asyncio
    async def test_get_building_caretakers(self, auth_client, assignment_data):
        """GET returns assigned caretakers for a building."""
        building_id = str(assignment_data["building"].id)
        caretaker_a_id = str(assignment_data["caretaker_a"].id)

        # Assign one caretaker
        await auth_client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_a_id]},
        )

        # Get assigned caretakers
        response = await auth_client.get(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["caretakers"]) == 1
        assert data["caretakers"][0]["name"] == "Anna Schmidt"

    @pytest.mark.asyncio
    async def test_list_caretakers(self, auth_client, assignment_data):
        """GET /dispatch/caretakers returns users with caretaker role."""
        response = await auth_client.get("/api/v1/dispatch/caretakers")
        assert response.status_code == 200
        data = response.json()
        # Should return both caretaker users
        assert len(data["caretakers"]) >= 2
        names = {c["name"] for c in data["caretakers"]}
        assert "Anna Schmidt" in names
        assert "Boris Weber" in names

    @pytest.mark.asyncio
    async def test_assign_requires_pm_role(
        self, make_auth_client, assignment_data, inspector_user
    ):
        """PUT /dispatch/buildings/{id}/caretakers requires PM role."""
        client = await make_auth_client(inspector_user)

        building_id = str(assignment_data["building"].id)
        caretaker_a_id = str(assignment_data["caretaker_a"].id)

        response = await client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_a_id]},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_replace_clears_previous_assignments(self, auth_client, assignment_data):
        """PUT with new user_ids replaces all previous assignments."""
        building_id = str(assignment_data["building"].id)
        caretaker_a_id = str(assignment_data["caretaker_a"].id)
        caretaker_b_id = str(assignment_data["caretaker_b"].id)

        # Assign A
        await auth_client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_a_id]},
        )

        # Replace with B
        await auth_client.put(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
            json={"user_ids": [caretaker_b_id]},
        )

        # Only B should remain
        response = await auth_client.get(
            f"/api/v1/dispatch/buildings/{building_id}/caretakers",
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["caretakers"]) == 1
        assert data["caretakers"][0]["name"] == "Boris Weber"
