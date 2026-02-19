"""Tests for SCIM token administration endpoints."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.scim_auth import generate_token, hash_token
from src.models.scim_token import ScimToken


class TestScimTokenCreate:
    """POST /api/v1/scim-admin/tokens."""

    @pytest.mark.asyncio
    async def test_create_token_returns_plaintext(self, auth_client):
        """Admin can create a SCIM token; plaintext returned once."""
        response = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "CI pipeline token"},
        )
        assert response.status_code == 201
        data = response.json()
        assert "token" in data
        assert len(data["token"]) == 96  # 48 bytes hex
        assert data["description"] == "CI pipeline token"
        assert data["id"] is not None

    @pytest.mark.asyncio
    async def test_create_token_with_expiry(self, auth_client):
        """Token with expires_in_days produces correct expires_at."""
        response = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Expiring token", "expires_in_days": 30},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["expires_at"] is not None

    @pytest.mark.asyncio
    async def test_max_two_active_tokens(self, auth_client):
        """Third active token creation returns 409."""
        await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token 1"},
        )
        await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token 2"},
        )
        response = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token 3"},
        )
        assert response.status_code == 409
        assert "Maximum 2 active" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_non_admin_cannot_create_token(
        self, make_auth_client, viewer_user
    ):
        """Non-admin user gets 403."""
        client = await make_auth_client(viewer_user)
        response = await client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Should fail"},
        )
        assert response.status_code == 403


class TestScimTokenList:
    """GET /api/v1/scim-admin/tokens."""

    @pytest.mark.asyncio
    async def test_list_tokens(self, auth_client):
        """Admin can list SCIM tokens."""
        await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Listable token"},
        )
        response = await auth_client.get("/api/v1/scim-admin/tokens")
        assert response.status_code == 200
        data = response.json()
        assert len(data["tokens"]) >= 1
        # Token hash should not be exposed
        for t in data["tokens"]:
            assert "token" not in t
            assert "token_hash" not in t

    @pytest.mark.asyncio
    async def test_list_tokens_includes_last_used_at(self, auth_client):
        """Token list includes last_used_at field (null initially)."""
        await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Fresh token"},
        )
        response = await auth_client.get("/api/v1/scim-admin/tokens")
        assert response.status_code == 200
        data = response.json()
        assert len(data["tokens"]) >= 1
        for t in data["tokens"]:
            assert "last_used_at" in t
            assert t["last_used_at"] is None  # Never used yet

    @pytest.mark.asyncio
    async def test_list_tokens_empty(self, auth_client):
        """Empty list when no tokens exist."""
        response = await auth_client.get("/api/v1/scim-admin/tokens")
        assert response.status_code == 200
        assert response.json()["tokens"] == []


class TestScimTokenRevoke:
    """DELETE /api/v1/scim-admin/tokens/{id}."""

    @pytest.mark.asyncio
    async def test_revoke_token(self, auth_client):
        """Admin can revoke a token."""
        create_resp = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "To revoke"},
        )
        token_id = create_resp.json()["id"]

        response = await auth_client.delete(f"/api/v1/scim-admin/tokens/{token_id}")
        assert response.status_code == 204

        # Verify it's inactive in the list
        list_resp = await auth_client.get("/api/v1/scim-admin/tokens")
        tokens = list_resp.json()["tokens"]
        revoked = [t for t in tokens if t["id"] == token_id]
        assert len(revoked) == 1
        assert revoked[0]["is_active"] is False

    @pytest.mark.asyncio
    async def test_revoke_nonexistent_token(self, auth_client):
        """Revoking unknown token returns 404."""
        fake_id = str(uuid.uuid4())
        response = await auth_client.delete(f"/api/v1/scim-admin/tokens/{fake_id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_revoke_allows_new_creation(self, auth_client):
        """After revoking one of two tokens, a new one can be created."""
        resp1 = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token A"},
        )
        await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token B"},
        )
        # Third should fail
        resp3 = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token C"},
        )
        assert resp3.status_code == 409

        # Revoke Token A
        token_a_id = resp1.json()["id"]
        await auth_client.delete(f"/api/v1/scim-admin/tokens/{token_a_id}")

        # Now Token C should succeed
        resp_new = await auth_client.post(
            "/api/v1/scim-admin/tokens",
            json={"description": "Token C (after revoke)"},
        )
        assert resp_new.status_code == 201
