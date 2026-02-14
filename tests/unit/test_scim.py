"""Tests for SCIM 2.0 provisioning endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.scim_auth import generate_token, hash_token
from src.models.organization import Organization
from src.models.scim_token import ScimToken
from src.models.user import User, UserRole


class TestScimAuth:
    """SCIM bearer token authentication."""

    @pytest.mark.asyncio
    async def test_no_token_returns_403(self, client):
        """Request without Authorization header returns 403."""
        response = await client.get("/scim/v2/Users")
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_invalid_token_returns_401(self, client):
        """Request with invalid token returns 401."""
        response = await client.get(
            "/scim/v2/Users",
            headers={"Authorization": "Bearer invalid-token-value"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_revoked_token_returns_401(
        self, async_session, test_org, client
    ):
        """Revoked token returns 401."""
        raw = generate_token()
        token = ScimToken(
            org_id=test_org.id,
            token_hash=hash_token(raw),
            is_active=False,
        )
        async_session.add(token)
        await async_session.flush()

        response = await client.get(
            "/scim/v2/Users",
            headers={"Authorization": f"Bearer {raw}"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_expired_token_returns_401(
        self, async_session, test_org, client
    ):
        """Expired token returns 401."""
        raw = generate_token()
        token = ScimToken(
            org_id=test_org.id,
            token_hash=hash_token(raw),
            is_active=True,
            expires_at=datetime.utcnow() - timedelta(hours=1),
        )
        async_session.add(token)
        await async_session.flush()

        response = await client.get(
            "/scim/v2/Users",
            headers={"Authorization": f"Bearer {raw}"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_valid_token_succeeds(self, scim_client):
        """Valid SCIM token returns 200."""
        response = await scim_client.get("/scim/v2/Users")
        assert response.status_code == 200


class TestScimDiscovery:
    """SCIM discovery endpoints."""

    @pytest.mark.asyncio
    async def test_service_provider_config(self, scim_client):
        """GET /scim/v2/ServiceProviderConfig returns capabilities."""
        response = await scim_client.get("/scim/v2/ServiceProviderConfig")
        assert response.status_code == 200
        data = response.json()
        assert "urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig" in data["schemas"]
        assert data["patch"]["supported"] is True
        assert data["filter"]["supported"] is True

    @pytest.mark.asyncio
    async def test_resource_types(self, scim_client):
        """GET /scim/v2/ResourceTypes returns User resource type."""
        response = await scim_client.get("/scim/v2/ResourceTypes")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "User"
        assert data[0]["endpoint"] == "/scim/v2/Users"

    @pytest.mark.asyncio
    async def test_schemas(self, scim_client):
        """GET /scim/v2/Schemas returns User schema."""
        response = await scim_client.get("/scim/v2/Schemas")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "urn:ietf:params:scim:schemas:core:2.0:User"


class TestScimUserCreate:
    """POST /scim/v2/Users."""

    @pytest.mark.asyncio
    async def test_create_user(self, scim_client):
        """Create a basic SCIM user with userName and externalId."""
        response = await scim_client.post(
            "/scim/v2/Users",
            json={
                "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
                "userName": "new.user@example.com",
                "externalId": "ext-001",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["userName"] == "new.user@example.com"
        assert data["externalId"] == "ext-001"
        assert data["active"] is True
        assert data["meta"]["resourceType"] == "User"
        assert "Location" in response.headers

    @pytest.mark.asyncio
    async def test_create_user_with_name(self, scim_client):
        """Create user with name.formatted."""
        response = await scim_client.post(
            "/scim/v2/Users",
            json={
                "userName": "named.user@example.com",
                "externalId": "ext-002",
                "name": {"formatted": "Named User"},
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"]["formatted"] == "Named User"

    @pytest.mark.asyncio
    async def test_duplicate_username_returns_409(self, scim_client):
        """Duplicate userName in same org returns 409."""
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "dup@example.com", "externalId": "ext-dup1"},
        )
        response = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "dup@example.com", "externalId": "ext-dup2"},
        )
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_duplicate_external_id_returns_409(self, scim_client):
        """Duplicate externalId in same org returns 409."""
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "a@example.com", "externalId": "ext-same"},
        )
        response = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "b@example.com", "externalId": "ext-same"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_create_user_defaults_to_viewer(
        self, scim_client, async_session
    ):
        """SCIM-provisioned users default to VIEWER role."""
        response = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "viewer.check@example.com", "externalId": "ext-role"},
        )
        assert response.status_code == 201
        user_id = response.json()["id"]

        from sqlalchemy import select

        result = await async_session.execute(
            select(User).where(User.id == uuid.UUID(user_id))
        )
        user = result.scalar_one()
        assert user.role == UserRole.VIEWER


class TestScimUserGet:
    """GET /scim/v2/Users/{id}."""

    @pytest.mark.asyncio
    async def test_get_user(self, scim_client):
        """Get an existing SCIM user."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "get.test@example.com", "externalId": "ext-get"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.get(f"/scim/v2/Users/{user_id}")
        assert response.status_code == 200
        assert response.json()["userName"] == "get.test@example.com"

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, scim_client):
        """Unknown UUID returns 404."""
        fake_id = str(uuid.uuid4())
        response = await scim_client.get(f"/scim/v2/Users/{fake_id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_user_in_other_org_returns_404(
        self, scim_client, async_session
    ):
        """User in a different org is not visible."""
        other_org = Organization(
            id=uuid.UUID("00000000-0000-4000-a000-000000000077"),
            name="Other Org",
            slug="other-org",
        )
        async_session.add(other_org)
        await async_session.flush()

        other_user = User(
            auth0_sub="scim|other-org-user",
            email="other@other.com",
            role=UserRole.VIEWER,
            org_id=other_org.id,
            is_active=True,
        )
        async_session.add(other_user)
        await async_session.flush()

        response = await scim_client.get(f"/scim/v2/Users/{other_user.id}")
        assert response.status_code == 404


class TestScimUserList:
    """GET /scim/v2/Users."""

    @pytest.mark.asyncio
    async def test_list_users(self, scim_client, test_user):
        """List returns users in the org."""
        response = await scim_client.get("/scim/v2/Users")
        assert response.status_code == 200
        data = response.json()
        assert data["totalResults"] >= 1
        assert "Resources" in data

    @pytest.mark.asyncio
    async def test_list_pagination(self, scim_client, test_user):
        """Pagination with startIndex and count."""
        # Create a couple of users
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "page1@example.com", "externalId": "ext-p1"},
        )
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "page2@example.com", "externalId": "ext-p2"},
        )

        response = await scim_client.get("/scim/v2/Users?startIndex=1&count=1")
        assert response.status_code == 200
        data = response.json()
        assert data["itemsPerPage"] == 1
        assert len(data["Resources"]) == 1

    @pytest.mark.asyncio
    async def test_filter_by_username(self, scim_client):
        """Filter by userName eq."""
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "findme@example.com", "externalId": "ext-find"},
        )
        response = await scim_client.get(
            '/scim/v2/Users?filter=userName eq "findme@example.com"'
        )
        assert response.status_code == 200
        data = response.json()
        assert data["totalResults"] == 1
        assert data["Resources"][0]["userName"] == "findme@example.com"

    @pytest.mark.asyncio
    async def test_filter_by_external_id(self, scim_client):
        """Filter by externalId eq."""
        await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "extfind@example.com", "externalId": "ext-unique-123"},
        )
        response = await scim_client.get(
            '/scim/v2/Users?filter=externalId eq "ext-unique-123"'
        )
        assert response.status_code == 200
        data = response.json()
        assert data["totalResults"] == 1
        assert data["Resources"][0]["externalId"] == "ext-unique-123"


class TestScimUserPatch:
    """PATCH /scim/v2/Users/{id}."""

    @pytest.mark.asyncio
    async def test_patch_deactivate(self, scim_client):
        """Deactivate user via PATCH."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "deactivate@example.com", "externalId": "ext-deact"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.patch(
            f"/scim/v2/Users/{user_id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "path": "active", "value": False}
                ],
            },
        )
        assert response.status_code == 200
        assert response.json()["active"] is False

    @pytest.mark.asyncio
    async def test_patch_update_name(self, scim_client):
        """Update name via PATCH."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "namepatch@example.com", "externalId": "ext-name"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.patch(
            f"/scim/v2/Users/{user_id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "path": "name.formatted", "value": "Updated Name"}
                ],
            },
        )
        assert response.status_code == 200
        assert response.json()["name"]["formatted"] == "Updated Name"

    @pytest.mark.asyncio
    async def test_patch_update_email(self, scim_client):
        """Update email via PATCH on userName."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "oldemail@example.com", "externalId": "ext-email"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.patch(
            f"/scim/v2/Users/{user_id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "path": "userName", "value": "newemail@example.com"}
                ],
            },
        )
        assert response.status_code == 200
        assert response.json()["userName"] == "newemail@example.com"

    @pytest.mark.asyncio
    async def test_patch_azure_ad_format(self, scim_client):
        """Azure AD PATCH format: no path, value is dict."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "azure@example.com", "externalId": "ext-azure"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.patch(
            f"/scim/v2/Users/{user_id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "value": {"active": False}}
                ],
            },
        )
        assert response.status_code == 200
        assert response.json()["active"] is False

    @pytest.mark.asyncio
    async def test_patch_not_found(self, scim_client):
        """PATCH on unknown user returns 404."""
        fake_id = str(uuid.uuid4())
        response = await scim_client.patch(
            f"/scim/v2/Users/{fake_id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "path": "active", "value": False}
                ],
            },
        )
        assert response.status_code == 404


class TestScimUserDelete:
    """DELETE /scim/v2/Users/{id}."""

    @pytest.mark.asyncio
    async def test_delete_deactivates_user(self, scim_client, async_session):
        """DELETE sets is_active=False and returns 204."""
        create_resp = await scim_client.post(
            "/scim/v2/Users",
            json={"userName": "delete@example.com", "externalId": "ext-del"},
        )
        user_id = create_resp.json()["id"]

        response = await scim_client.delete(f"/scim/v2/Users/{user_id}")
        assert response.status_code == 204

        # Verify user is deactivated, not deleted
        from sqlalchemy import select

        result = await async_session.execute(
            select(User).where(User.id == uuid.UUID(user_id))
        )
        user = result.scalar_one()
        assert user.is_active is False

    @pytest.mark.asyncio
    async def test_delete_not_found(self, scim_client):
        """DELETE on unknown user returns 404."""
        fake_id = str(uuid.uuid4())
        response = await scim_client.delete(f"/scim/v2/Users/{fake_id}")
        assert response.status_code == 404


class TestScimOrgIsolation:
    """Cross-organization isolation for SCIM operations."""

    @pytest.mark.asyncio
    async def test_user_not_visible_to_other_org(
        self, scim_client, async_session
    ):
        """Users in other orgs are not listed."""
        other_org = Organization(
            id=uuid.UUID("00000000-0000-4000-a000-000000000066"),
            name="Isolated Org",
            slug="isolated-org",
        )
        async_session.add(other_org)
        await async_session.flush()

        other_user = User(
            auth0_sub="scim|isolated-user",
            email="isolated@other.com",
            role=UserRole.VIEWER,
            org_id=other_org.id,
            is_active=True,
        )
        async_session.add(other_user)
        await async_session.flush()

        response = await scim_client.get(
            f'/scim/v2/Users?filter=userName eq "isolated@other.com"'
        )
        assert response.status_code == 200
        assert response.json()["totalResults"] == 0

    @pytest.mark.asyncio
    async def test_cannot_modify_user_in_other_org(
        self, scim_client, async_session
    ):
        """PATCH on user in another org returns 404."""
        other_org = Organization(
            id=uuid.UUID("00000000-0000-4000-a000-000000000055"),
            name="Cross Org",
            slug="cross-org",
        )
        async_session.add(other_org)
        await async_session.flush()

        other_user = User(
            auth0_sub="scim|cross-org-user",
            email="cross@other.com",
            role=UserRole.VIEWER,
            org_id=other_org.id,
            is_active=True,
        )
        async_session.add(other_user)
        await async_session.flush()

        response = await scim_client.patch(
            f"/scim/v2/Users/{other_user.id}",
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": [
                    {"op": "replace", "path": "active", "value": False}
                ],
            },
        )
        assert response.status_code == 404
