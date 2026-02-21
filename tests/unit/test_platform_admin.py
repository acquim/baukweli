"""Tests for platform tenancy: admin endpoints, cross-org reads, write blocking."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_async_session
from src.main import app
from src.models.building import Building
from src.models.organization import Organization
from src.models.ticket import Ticket
from src.models.vendor import Vendor


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def second_org(async_session: AsyncSession):
    """A second tenant org (separate from test_org)."""
    org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000070"),
        name="Second Tenant",
        slug="second-tenant",
    )
    async_session.add(org)
    await async_session.flush()
    return org


@pytest_asyncio.fixture
async def second_org_building(async_session: AsyncSession, second_org):
    """Building belonging to the second org."""
    b = Building(
        erp_id="SO-001",
        address="Otherstraße 1",
        risk_score=40.0,
        org_id=second_org.id,
    )
    async_session.add(b)
    await async_session.flush()
    return b


@pytest_asyncio.fixture
async def test_building(async_session: AsyncSession, test_org):
    """Building belonging to the default test org."""
    b = Building(
        erp_id="TO-001",
        address="Teststraße 1",
        risk_score=55.0,
        org_id=test_org.id,
    )
    async_session.add(b)
    await async_session.flush()
    return b


@pytest_asyncio.fixture
async def test_vendor(async_session: AsyncSession, test_org):
    """Vendor belonging to the default test org."""
    v = Vendor(
        name="TestVendor GmbH",
        contact_email="v@test.de",
        org_id=test_org.id,
    )
    async_session.add(v)
    await async_session.flush()
    return v


# ---------------------------------------------------------------------------
# Platform Admin CRUD
# ---------------------------------------------------------------------------


class TestPlatformAdminCRUD:
    """Tests for /admin/organizations endpoints."""

    @pytest.mark.asyncio
    async def test_list_organizations(self, async_session, platform_admin, test_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.get("/api/v1/admin/organizations")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 2  # platform + test org
        slugs = [item["slug"] for item in data["items"]]
        assert "baukweli" in slugs
        assert "test-org" in slugs

    @pytest.mark.asyncio
    async def test_create_organization(self, async_session, platform_admin, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.post(
            "/api/v1/admin/organizations",
            json={"name": "New Tenant", "slug": "new-tenant", "domain": "newtenant.de"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "New Tenant"
        assert data["slug"] == "new-tenant"
        assert data["domain"] == "newtenant.de"
        assert data["is_platform"] is False

    @pytest.mark.asyncio
    async def test_create_organization_duplicate_slug(self, async_session, platform_admin, test_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.post(
            "/api/v1/admin/organizations",
            json={"name": "Duplicate", "slug": "test-org"},
        )
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_update_organization(self, async_session, platform_admin, test_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.patch(
            f"/api/v1/admin/organizations/{test_org.id}",
            json={"name": "Renamed Org"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed Org"

    @pytest.mark.asyncio
    async def test_suspend_organization(self, async_session, platform_admin, test_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.post(f"/api/v1/admin/organizations/{test_org.id}/suspend")
        assert resp.status_code == 200
        assert resp.json()["tenant_status"] == "suspended"

    @pytest.mark.asyncio
    async def test_activate_organization(self, async_session, platform_admin, test_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        # Suspend first, then activate
        await client.post(f"/api/v1/admin/organizations/{test_org.id}/suspend")
        resp = await client.post(f"/api/v1/admin/organizations/{test_org.id}/activate")
        assert resp.status_code == 200
        assert resp.json()["tenant_status"] == "active"

    @pytest.mark.asyncio
    async def test_cannot_suspend_platform_org(self, async_session, platform_admin, platform_org, make_auth_client):
        client = await make_auth_client(platform_admin)
        resp = await client.post(f"/api/v1/admin/organizations/{platform_org.id}/suspend")
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_non_platform_admin_gets_403(self, async_session, test_user, make_auth_client):
        """Regular admin cannot access platform admin endpoints."""
        client = await make_auth_client(test_user)
        resp = await client.get("/api/v1/admin/organizations")
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Cross-Org Reads
# ---------------------------------------------------------------------------


class TestCrossOrgReads:
    """Platform user can read data across organizations."""

    @pytest.mark.asyncio
    async def test_platform_user_sees_scoped_org_buildings(
        self, async_session, platform_admin, test_org, second_org, test_building, second_org_building, make_auth_client,
    ):
        """Platform user with scope_org_id sees that org's buildings."""
        client = await make_auth_client(platform_admin)
        # Scope to test_org — sees its building
        resp = await client.get(f"/api/v1/buildings?scope_org_id={test_org.id}")
        assert resp.status_code == 200
        erp_ids = [b["erp_id"] for b in resp.json()["items"]]
        assert "TO-001" in erp_ids
        assert "SO-001" not in erp_ids
        # Scope to second_org — sees its building
        resp2 = await client.get(f"/api/v1/buildings?scope_org_id={second_org.id}")
        assert resp2.status_code == 200
        erp_ids2 = [b["erp_id"] for b in resp2.json()["items"]]
        assert "SO-001" in erp_ids2
        assert "TO-001" not in erp_ids2

    @pytest.mark.asyncio
    async def test_scope_org_id_filters_buildings(
        self, async_session, platform_admin, test_org, second_org, test_building, second_org_building, make_auth_client,
    ):
        """Platform user with scope_org_id sees only that org's buildings."""
        client = await make_auth_client(platform_admin)
        resp = await client.get(f"/api/v1/buildings?scope_org_id={test_org.id}")
        assert resp.status_code == 200
        data = resp.json()
        erp_ids = [b["erp_id"] for b in data["items"]]
        assert "TO-001" in erp_ids
        assert "SO-001" not in erp_ids

    @pytest.mark.asyncio
    async def test_platform_user_sees_dashboard_summary(
        self, async_session, platform_admin, test_org, test_building, make_auth_client,
    ):
        """Platform user can fetch dashboard summary."""
        client = await make_auth_client(platform_admin)
        resp = await client.get("/api/v1/dashboard/summary")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_platform_user_sees_vendors_when_scoped(
        self, async_session, platform_admin, test_org, test_vendor, make_auth_client,
    ):
        """Platform user can list vendors when scoped to a tenant org."""
        client = await make_auth_client(platform_admin)
        resp = await client.get(f"/api/v1/dashboard/vendors?scope_org_id={test_org.id}")
        assert resp.status_code == 200
        names = [v["name"] for v in resp.json()["vendors"]]
        assert "TestVendor GmbH" in names


# ---------------------------------------------------------------------------
# Write Blocking
# ---------------------------------------------------------------------------


class TestWriteBlocking:
    """Platform users are blocked from tenant-mutating endpoints."""

    @pytest.mark.asyncio
    async def test_platform_user_cannot_create_vendor(
        self, async_session, platform_admin, test_org, make_auth_client,
    ):
        client = await make_auth_client(platform_admin)
        resp = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Blocked Vendor", "contact_email": "x@y.de"},
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_platform_user_cannot_ingest_csv(
        self, async_session, platform_admin, test_org, make_auth_client, sample_immoware24_csv,
    ):
        client = await make_auth_client(platform_admin)
        resp = await client.post(
            "/api/v1/ingest/csv",
            files={"file": ("test.csv", sample_immoware24_csv, "text/csv")},
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_platform_user_cannot_create_dispatch_task(
        self, async_session, platform_admin, test_org, test_building, make_auth_client,
    ):
        client = await make_auth_client(platform_admin)
        resp = await client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": str(test_building.id),
                "assigned_to": str(uuid.uuid4()),
                "title": "Blocked Task",
                "message": "This should be blocked",
                "priority": "normal",
            },
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_platform_user_can_update_own_org_settings(
        self, async_session, platform_admin, make_auth_client,
    ):
        """Platform admin can update their own (platform) org settings."""
        client = await make_auth_client(platform_admin)
        resp = await client.patch(
            "/api/v1/organization",
            json={"name": "Platform Renamed"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Platform Renamed"


# ---------------------------------------------------------------------------
# Isolation Regression
# ---------------------------------------------------------------------------


class TestIsolationRegression:
    """Regular users still cannot see other orgs' data."""

    @pytest.mark.asyncio
    async def test_regular_user_cannot_see_other_org_buildings(
        self, async_session, test_user, second_org, second_org_building, make_auth_client,
    ):
        """Regular user sees only their own org's buildings (not second org)."""
        client = await make_auth_client(test_user)
        resp = await client.get("/api/v1/buildings")
        assert resp.status_code == 200
        data = resp.json()
        erp_ids = [b["erp_id"] for b in data["items"]]
        assert "SO-001" not in erp_ids

    @pytest.mark.asyncio
    async def test_regular_user_scope_org_id_ignored(
        self, async_session, test_user, second_org, second_org_building, make_auth_client,
    ):
        """scope_org_id from a regular user is ignored — still sees only own org."""
        client = await make_auth_client(test_user)
        resp = await client.get(f"/api/v1/buildings?scope_org_id={second_org.id}")
        assert resp.status_code == 200
        data = resp.json()
        erp_ids = [b["erp_id"] for b in data["items"]]
        assert "SO-001" not in erp_ids

    @pytest.mark.asyncio
    async def test_auth_me_shows_is_platform_user(
        self, async_session, platform_admin, make_auth_client,
    ):
        """Platform admin sees is_platform_user=True in /auth/me."""
        client = await make_auth_client(platform_admin)
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        assert resp.json()["is_platform_user"] is True

    @pytest.mark.asyncio
    async def test_auth_me_regular_user_not_platform(
        self, async_session, test_user, make_auth_client,
    ):
        """Regular admin sees is_platform_user=False in /auth/me."""
        client = await make_auth_client(test_user)
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        assert resp.json()["is_platform_user"] is False
