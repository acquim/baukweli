"""Tests for role mappings CRUD API endpoints."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.role_mapping import RoleMapping
from src.models.user import UserRole


@pytest_asyncio.fixture
async def seed_mapping(async_session: AsyncSession, test_org):
    """Create a seed role mapping for the test org."""
    mapping = RoleMapping(
        id=uuid.UUID("00000000-0000-4000-a000-000000000070"),
        org_id=test_org.id,
        external_group="AD_PropertyManagers",
        role=UserRole.PM,
        version=1,
    )
    async_session.add(mapping)
    await async_session.flush()
    return mapping


class TestListRoleMappings:
    """GET /api/v1/role-mappings"""

    @pytest.mark.asyncio
    async def test_list_empty(self, auth_client):
        """List returns empty when no mappings exist."""
        response = await auth_client.get("/api/v1/role-mappings")
        assert response.status_code == 200
        data = response.json()
        assert data["mappings"] == []

    @pytest.mark.asyncio
    async def test_list_with_mappings(self, auth_client, seed_mapping):
        """List returns existing mappings."""
        response = await auth_client.get("/api/v1/role-mappings")
        assert response.status_code == 200
        data = response.json()
        assert len(data["mappings"]) == 1
        assert data["mappings"][0]["external_group"] == "AD_PropertyManagers"
        assert data["mappings"][0]["role"] == "pm"
        assert data["mappings"][0]["version"] == 1


class TestCreateRoleMapping:
    """POST /api/v1/role-mappings"""

    @pytest.mark.asyncio
    async def test_create_success(self, auth_client):
        """Create a new mapping successfully."""
        response = await auth_client.post(
            "/api/v1/role-mappings",
            json={"external_group": "AD_Caretakers", "role": "caretaker"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["external_group"] == "AD_Caretakers"
        assert data["role"] == "caretaker"
        assert data["version"] == 1

    @pytest.mark.asyncio
    async def test_create_duplicate_returns_409(self, auth_client, seed_mapping):
        """Duplicate (org_id, external_group) returns 409."""
        response = await auth_client.post(
            "/api/v1/role-mappings",
            json={"external_group": "AD_PropertyManagers", "role": "caretaker"},
        )
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_create_invalid_role_returns_422(self, auth_client):
        """Invalid role string returns 422."""
        response = await auth_client.post(
            "/api/v1/role-mappings",
            json={"external_group": "SomeGroup", "role": "superadmin"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_deprecated_role_returns_422(self, auth_client):
        """Deprecated role names (manager, inspector) are rejected."""
        response = await auth_client.post(
            "/api/v1/role-mappings",
            json={"external_group": "SomeGroup", "role": "manager"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_admin_role_succeeds(self, auth_client):
        """Admin can be assigned via group mappings (org admin != platform admin)."""
        response = await auth_client.post(
            "/api/v1/role-mappings",
            json={"external_group": "SomeGroup", "role": "admin"},
        )
        assert response.status_code == 201


class TestUpdateRoleMapping:
    """PUT /api/v1/role-mappings/{id}"""

    @pytest.mark.asyncio
    async def test_update_success(self, auth_client, seed_mapping):
        """Update role with correct version succeeds."""
        mapping_id = str(seed_mapping.id)
        response = await auth_client.put(
            f"/api/v1/role-mappings/{mapping_id}",
            json={"role": "auditor", "version": 1},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "auditor"
        assert data["version"] == 2

    @pytest.mark.asyncio
    async def test_update_stale_version_returns_409(self, auth_client, seed_mapping):
        """Update with stale version returns 409 (optimistic lock)."""
        mapping_id = str(seed_mapping.id)
        # First update: version 1 → 2
        response = await auth_client.put(
            f"/api/v1/role-mappings/{mapping_id}",
            json={"role": "auditor", "version": 1},
        )
        assert response.status_code == 200

        # Second update with stale version 1
        response = await auth_client.put(
            f"/api/v1/role-mappings/{mapping_id}",
            json={"role": "caretaker", "version": 1},
        )
        assert response.status_code == 409
        assert "modified by another user" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_update_not_found(self, auth_client):
        """Update non-existent mapping returns 404."""
        fake_id = str(uuid.uuid4())
        response = await auth_client.put(
            f"/api/v1/role-mappings/{fake_id}",
            json={"role": "caretaker", "version": 1},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_to_admin_succeeds(self, auth_client, seed_mapping):
        """Can update a mapping to admin role (org admin != platform admin)."""
        mapping_id = str(seed_mapping.id)
        response = await auth_client.put(
            f"/api/v1/role-mappings/{mapping_id}",
            json={"role": "admin", "version": 1},
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_update_invalid_role_returns_422(self, auth_client, seed_mapping):
        """Update with invalid role returns 422."""
        mapping_id = str(seed_mapping.id)
        response = await auth_client.put(
            f"/api/v1/role-mappings/{mapping_id}",
            json={"role": "superadmin", "version": 1},
        )
        assert response.status_code == 422


class TestDeleteRoleMapping:
    """DELETE /api/v1/role-mappings/{id}"""

    @pytest.mark.asyncio
    async def test_delete_success(self, auth_client, seed_mapping):
        """Delete an existing mapping returns 204."""
        mapping_id = str(seed_mapping.id)
        response = await auth_client.delete(f"/api/v1/role-mappings/{mapping_id}")
        assert response.status_code == 204

        # Verify it's gone
        response = await auth_client.get("/api/v1/role-mappings")
        assert response.status_code == 200
        assert len(response.json()["mappings"]) == 0

    @pytest.mark.asyncio
    async def test_delete_not_found(self, auth_client):
        """Delete non-existent mapping returns 404."""
        fake_id = str(uuid.uuid4())
        response = await auth_client.delete(f"/api/v1/role-mappings/{fake_id}")
        assert response.status_code == 404


class TestRoleMappingRBAC:
    """Non-admin users should be blocked from role mapping endpoints."""

    @pytest.mark.asyncio
    async def test_viewer_blocked(self, make_auth_client, viewer_user):
        """Viewer gets 403 on all role mapping endpoints."""
        client = await make_auth_client(viewer_user)

        response = await client.get("/api/v1/role-mappings")
        assert response.status_code == 403

        response = await client.post(
            "/api/v1/role-mappings",
            json={"external_group": "Test", "role": "viewer"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_pm_blocked(self, make_auth_client, manager_user):
        """PM user gets 403 on role mapping endpoints."""
        client = await make_auth_client(manager_user)

        response = await client.get("/api/v1/role-mappings")
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_caretaker_blocked(self, make_auth_client, inspector_user):
        """Caretaker user gets 403 on role mapping endpoints."""
        client = await make_auth_client(inspector_user)

        response = await client.get("/api/v1/role-mappings")
        assert response.status_code == 403
