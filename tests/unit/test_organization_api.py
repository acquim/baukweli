"""Tests for organization API endpoints."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.organization import Organization


@pytest.mark.asyncio
async def test_get_org_returns_details(auth_client, test_org):
    """GET /api/v1/organization returns org details with sso_enabled."""
    resp = await auth_client.get("/api/v1/organization")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Test Organization"
    assert data["slug"] == "test-org"
    assert data["sso_enabled"] is False
    assert data["id"] == str(test_org.id)


@pytest.mark.asyncio
async def test_get_org_non_admin_forbidden(make_auth_client, viewer_user):
    """Viewer gets 403 on GET /api/v1/organization."""
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/organization")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_domain(auth_client, test_org):
    """PATCH /api/v1/organization can update domain."""
    resp = await auth_client.patch(
        "/api/v1/organization",
        json={"domain": "example.com"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["domain"] == "example.com"
    assert data["name"] == "Test Organization"


@pytest.mark.asyncio
async def test_update_name(auth_client, test_org):
    """PATCH /api/v1/organization can update name."""
    resp = await auth_client.patch(
        "/api/v1/organization",
        json={"name": "Renamed Org"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Renamed Org"


@pytest.mark.asyncio
async def test_update_partial_preserves_other_fields(auth_client, test_org, async_session):
    """PATCH one field doesn't reset the other."""
    test_org.domain = "original.com"
    await async_session.flush()

    resp = await auth_client.patch(
        "/api/v1/organization",
        json={"name": "New Name"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "New Name"
    assert data["domain"] == "original.com"


@pytest.mark.asyncio
async def test_sso_enabled_reflects_auth0_org_id(auth_client, test_org, async_session):
    """sso_enabled is True when auth0_org_id is set."""
    test_org.auth0_org_id = "org_abc123"
    await async_session.flush()

    resp = await auth_client.get("/api/v1/organization")
    assert resp.status_code == 200
    data = resp.json()
    assert data["sso_enabled"] is True
    assert data["auth0_org_id"] == "org_abc123"


@pytest.mark.asyncio
async def test_get_org_returns_tenant_status(auth_client, test_org):
    """GET /organization includes tenant_status field."""
    resp = await auth_client.get("/api/v1/organization")
    assert resp.status_code == 200
    data = resp.json()
    assert "tenant_status" in data
    assert data["tenant_status"] == "active"


@pytest.mark.asyncio
async def test_new_org_defaults_to_active(async_session):
    """Newly created org defaults to tenant_status='active'."""
    org = Organization(
        name="Fresh Org",
        slug="fresh-org",
    )
    async_session.add(org)
    await async_session.flush()
    assert org.tenant_status == "active"
