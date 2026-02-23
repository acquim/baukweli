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


# ======================================================================
# SSO Wizard Tests
# ======================================================================


@pytest.mark.asyncio
async def test_sso_status_initial(auth_client, test_org):
    """GET /organization/sso/status returns empty state for fresh org."""
    resp = await auth_client.get("/api/v1/organization/sso/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["wizard_step"] is None
    assert data["sso_enabled"] is False
    assert data["idp_type"] is None


@pytest.mark.asyncio
async def test_sso_check_domain_available(auth_client, test_org):
    """POST /organization/sso/check-domain returns available for unclaimed domain."""
    resp = await auth_client.post(
        "/api/v1/organization/sso/check-domain",
        json={"domain": "newdomain.com"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is True


@pytest.mark.asyncio
async def test_sso_check_domain_taken(auth_client, test_org, async_session):
    """POST /organization/sso/check-domain returns unavailable for taken domain."""
    other_org = Organization(
        name="Other Org",
        slug="other-org",
        domain="taken.com",
    )
    async_session.add(other_org)
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/organization/sso/check-domain",
        json={"domain": "taken.com"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is False


@pytest.mark.asyncio
async def test_sso_check_domain_invalid(auth_client, test_org):
    """POST /organization/sso/check-domain rejects invalid domain format."""
    resp = await auth_client.post(
        "/api/v1/organization/sso/check-domain",
        json={"domain": "not a domain"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_sso_claim_domain(auth_client, test_org):
    """POST /organization/sso/claim-domain sets domain and auth0_org_id."""
    resp = await auth_client.post(
        "/api/v1/organization/sso/claim-domain",
        json={"domain": "example.com"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is True
    assert data["wizard_step"] == "domain_claimed"
    assert data["auth0_org_id"] is not None
    assert data["auth0_org_id"].startswith("org_local_")


@pytest.mark.asyncio
async def test_sso_claim_domain_conflict(auth_client, test_org, async_session):
    """POST /organization/sso/claim-domain returns 409 when domain is taken."""
    other_org = Organization(
        name="Other Org",
        slug="other-org-2",
        domain="conflict.com",
    )
    async_session.add(other_org)
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/organization/sso/claim-domain",
        json={"domain": "conflict.com"},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_sso_configure_connection(auth_client, test_org, async_session):
    """POST /organization/sso/connection stores IdP config after domain claim."""
    # First claim a domain
    test_org.auth0_org_id = "org_test123"
    await async_session.flush()

    resp = await auth_client.post(
        "/api/v1/organization/sso/connection",
        json={
            "idp_type": "okta",
            "okta_domain": "mycompany.okta.com",
            "client_id": "abc123",
            "client_secret": "secret456",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["idp_type"] == "okta"
    assert data["status"] == "configured"
    assert data["wizard_step"] == "connection_configured"
    assert data["connection_id"].startswith("con_local_")


@pytest.mark.asyncio
async def test_sso_configure_connection_requires_domain(auth_client, test_org):
    """POST /organization/sso/connection returns 400 without domain claim."""
    resp = await auth_client.post(
        "/api/v1/organization/sso/connection",
        json={"idp_type": "okta", "okta_domain": "x.okta.com"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_sso_test_connection(auth_client, test_org, async_session):
    """POST /organization/sso/test returns success for local stub."""
    test_org.auth0_org_id = "org_test456"
    test_org.settings = {"sso": {"connection_id": "con_test", "wizard_step": "connection_configured"}}
    await async_session.flush()

    resp = await auth_client.post("/api/v1/organization/sso/test")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["tested_at"] is not None


@pytest.mark.asyncio
async def test_sso_test_no_connection(auth_client, test_org):
    """POST /organization/sso/test returns not_available when no connection."""
    resp = await auth_client.post("/api/v1/organization/sso/test")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "not_available"


@pytest.mark.asyncio
async def test_sso_activate(auth_client, test_org, async_session):
    """POST /organization/sso/activate sets wizard_step to active."""
    test_org.auth0_org_id = "org_test789"
    test_org.settings = {"sso": {"wizard_step": "tested", "connection_id": "con_x"}}
    await async_session.flush()

    resp = await auth_client.post("/api/v1/organization/sso/activate")
    assert resp.status_code == 200
    data = resp.json()
    assert data["wizard_step"] == "active"


@pytest.mark.asyncio
async def test_sso_activate_requires_testing(auth_client, test_org, async_session):
    """POST /organization/sso/activate returns 400 if not tested."""
    test_org.settings = {"sso": {"wizard_step": "domain_claimed"}}
    await async_session.flush()

    resp = await auth_client.post("/api/v1/organization/sso/activate")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_sso_reset(auth_client, test_org, async_session):
    """DELETE /organization/sso clears SSO config."""
    test_org.auth0_org_id = "org_to_clear"
    test_org.settings = {"sso": {"wizard_step": "active", "connection_id": "con_y"}}
    await async_session.flush()

    resp = await auth_client.delete("/api/v1/organization/sso")
    assert resp.status_code == 200
    data = resp.json()
    assert data["wizard_step"] is None

    # Verify reset via status
    status_resp = await auth_client.get("/api/v1/organization/sso/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["wizard_step"] is None
    assert status_data["sso_enabled"] is False


@pytest.mark.asyncio
async def test_sso_viewer_forbidden(make_auth_client, viewer_user):
    """Viewer gets 403 on SSO endpoints."""
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/organization/sso/status")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_sso_full_flow(auth_client, test_org):
    """End-to-end: claim → configure → test → activate."""
    # 1. Claim domain
    resp = await auth_client.post(
        "/api/v1/organization/sso/claim-domain",
        json={"domain": "fullflow.com"},
    )
    assert resp.status_code == 200
    assert resp.json()["wizard_step"] == "domain_claimed"

    # 2. Configure connection
    resp = await auth_client.post(
        "/api/v1/organization/sso/connection",
        json={"idp_type": "google_workspace", "google_hd": "fullflow.com"},
    )
    assert resp.status_code == 200
    assert resp.json()["wizard_step"] == "connection_configured"

    # 3. Test connection
    resp = await auth_client.post("/api/v1/organization/sso/test")
    assert resp.status_code == 200
    assert resp.json()["status"] == "success"

    # 4. Activate
    resp = await auth_client.post("/api/v1/organization/sso/activate")
    assert resp.status_code == 200
    assert resp.json()["wizard_step"] == "active"

    # 5. Verify final status
    resp = await auth_client.get("/api/v1/organization/sso/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["wizard_step"] == "active"
    assert data["sso_enabled"] is True
    assert data["idp_type"] == "google_workspace"


# ======================================================================
# Digest Settings RBAC Tests
# ======================================================================


@pytest.mark.asyncio
async def test_pm_can_get_digest_settings(make_auth_client, manager_user):
    """PM user can GET /organization/digest-settings."""
    client = await make_auth_client(manager_user)
    resp = await client.get("/api/v1/organization/digest-settings")
    assert resp.status_code == 200
    data = resp.json()
    assert "frequency" in data


@pytest.mark.asyncio
async def test_pm_can_patch_digest_settings(make_auth_client, manager_user):
    """PM user can PATCH /organization/digest-settings."""
    client = await make_auth_client(manager_user)
    resp = await client.patch(
        "/api/v1/organization/digest-settings",
        json={"frequency": "weekly"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["frequency"] == "weekly"


@pytest.mark.asyncio
async def test_pm_can_preview_digest(make_auth_client, manager_user):
    """PM user can POST /organization/digest-preview."""
    client = await make_auth_client(manager_user)
    resp = await client.post("/api/v1/organization/digest-preview")
    assert resp.status_code == 200
    data = resp.json()
    assert "html" in data


@pytest.mark.asyncio
async def test_pm_forbidden_on_vendor_governance(make_auth_client, manager_user):
    """PM user gets 403 on GET /organization/vendor-governance."""
    client = await make_auth_client(manager_user)
    resp = await client.get("/api/v1/organization/vendor-governance")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_pm_forbidden_on_webhooks(make_auth_client, manager_user):
    """PM user gets 403 on GET /organization/webhooks."""
    client = await make_auth_client(manager_user)
    resp = await client.get("/api/v1/organization/webhooks")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_pm_forbidden_on_sla_settings(make_auth_client, manager_user):
    """PM user gets 403 on GET /organization/sla-settings."""
    client = await make_auth_client(manager_user)
    resp = await client.get("/api/v1/organization/sla-settings")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_viewer_forbidden_on_digest_settings(make_auth_client, viewer_user):
    """Viewer gets 403 on GET /organization/digest-settings."""
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/organization/digest-settings")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_caretaker_forbidden_on_digest_settings(make_auth_client, inspector_user):
    """Caretaker gets 403 on GET /organization/digest-settings."""
    client = await make_auth_client(inspector_user)
    resp = await client.get("/api/v1/organization/digest-settings")
    assert resp.status_code == 403
