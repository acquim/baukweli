"""Tests for POST /api/v1/auth/discover tenant discovery endpoint."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.organization import Organization


@pytest_asyncio.fixture
async def sso_org(async_session: AsyncSession):
    """Create an organization with SSO (auth0_org_id + domain) configured."""
    org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000070"),
        name="Acme Corp",
        slug="acme-corp",
        domain="acme.com",
        auth0_org_id="org_acme123",
    )
    async_session.add(org)
    await async_session.commit()
    return org


@pytest_asyncio.fixture
async def non_sso_org(async_session: AsyncSession):
    """Create an organization with a domain but no auth0_org_id."""
    org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000071"),
        name="Local Corp",
        slug="local-corp",
        domain="localcorp.de",
        auth0_org_id=None,
    )
    async_session.add(org)
    await async_session.commit()
    return org


class TestDiscoverSSO:
    """Test SSO discovery when matching org exists."""

    @pytest.mark.asyncio
    async def test_matching_domain_returns_sso_true(self, client, sso_org):
        """Email domain matching SSO org should return sso=True."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@acme.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is True
        assert data["organization_name"] == "Acme Corp"
        assert data["auth0_org_id"] == "org_acme123"

    @pytest.mark.asyncio
    async def test_case_insensitive_domain_matching(self, client, sso_org):
        """Domain matching should be case-insensitive."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@ACME.COM"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is True
        assert data["auth0_org_id"] == "org_acme123"

    @pytest.mark.asyncio
    async def test_mixed_case_domain(self, client, sso_org):
        """Mixed-case domain should still match."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@Acme.Com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is True


class TestDiscoverNoSSO:
    """Test discovery when no SSO org matches."""

    @pytest.mark.asyncio
    async def test_no_matching_domain_returns_sso_false(self, client):
        """Email domain with no matching org should return sso=False."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@unknown-domain.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is False
        assert data["organization_name"] is None
        assert data["auth0_org_id"] is None

    @pytest.mark.asyncio
    async def test_org_without_auth0_id_returns_sso_false(self, client, non_sso_org):
        """Org exists with matching domain but no auth0_org_id -> sso=False."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@localcorp.de"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is False


class TestDiscoverValidation:
    """Test input validation for the discover endpoint."""

    @pytest.mark.asyncio
    async def test_invalid_email_returns_422(self, client):
        """Invalid email format should return 422."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "not-an-email"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_email_returns_422(self, client):
        """Missing email field should return 422."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={},
        )
        assert response.status_code == 422


class TestDiscoverPublicAccess:
    """Test that the discover endpoint works without authentication."""

    @pytest.mark.asyncio
    async def test_endpoint_works_without_auth(self, client, sso_org):
        """The discover endpoint should be accessible without a Bearer token."""
        # The `client` fixture has no auth override — this verifies
        # the endpoint is truly public and doesn't require authentication.
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@acme.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sso"] is True

    @pytest.mark.asyncio
    async def test_empty_db_returns_sso_false(self, client):
        """With no organizations in DB, discover should return sso=False."""
        response = await client.post(
            "/api/v1/auth/discover",
            json={"email": "user@anything.com"},
        )
        assert response.status_code == 200
        assert response.json()["sso"] is False
