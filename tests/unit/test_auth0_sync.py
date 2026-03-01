"""Tests for Auth0 → DB sync service + API endpoints."""

import uuid
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.auth import _get_current_user_core
from src.core.database import get_async_session
from src.main import app
from src.models.organization import Organization
from src.models.role_mapping import RoleMapping
from src.models.user import User, UserRole
from src.sync.auth0_sync import (
    Auth0ClientProtocol,
    Auth0Syncer,
    Auth0User,
    SyncResult,
)

# ---------------------------------------------------------------------------
# Fake Auth0 client for tests
# ---------------------------------------------------------------------------


class FakeAuth0Client:
    """In-memory Auth0 client implementing Auth0ClientProtocol."""

    def __init__(
        self,
        users: list[Auth0User] | None = None,
        user_roles: dict[str, list[str]] | None = None,
        organizations: list[dict] | None = None,
        org_members: dict[str, list[str]] | None = None,
        org_member_roles: dict[str, dict[str, list[str]]] | None = None,
    ) -> None:
        self._users = users or []
        self._user_roles = user_roles or {}
        self._organizations = organizations or []
        self._org_members = org_members or {}
        # {org_id: {user_id: [role, ...]}}
        self._org_member_roles = org_member_roles or {}

    async def list_users(self) -> list[Auth0User]:
        return list(self._users)

    async def get_user_roles(self, user_id: str) -> list[str]:
        return self._user_roles.get(user_id, [])

    async def get_org_member_roles(self, org_id: str, user_id: str) -> list[str]:
        return self._org_member_roles.get(org_id, {}).get(user_id, [])

    async def list_organizations(self) -> list[dict]:
        return list(self._organizations)

    async def list_org_members(self, org_id: str) -> list[str]:
        return self._org_members.get(org_id, [])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ORG_ID = uuid.UUID("00000000-0000-4000-a000-000000000001")
ORG2_ID = uuid.UUID("00000000-0000-4000-a000-000000000002")


@pytest_asyncio.fixture
async def default_org(async_session: AsyncSession) -> Organization:
    org = Organization(
        id=ORG_ID,
        name="Default Org",
        slug="default",
        auth0_org_id="org_auth0_default",
        domain="example.com",
    )
    async_session.add(org)
    await async_session.flush()
    return org


@pytest_asyncio.fixture
async def second_org(async_session: AsyncSession) -> Organization:
    org = Organization(
        id=ORG2_ID,
        name="Second Org",
        slug="second",
        auth0_org_id="org_auth0_second",
        domain="second.com",
    )
    async_session.add(org)
    await async_session.flush()
    return org


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_creates_new_users(async_session: AsyncSession, default_org):
    """New Auth0 users are created in the DB with correct roles."""
    fake_client = FakeAuth0Client(
        users=[
            Auth0User(user_id="auth0|user1", email="alice@example.com", name="Alice"),
            Auth0User(user_id="auth0|user2", email="bob@example.com", name="Bob"),
        ],
        user_roles={
            "auth0|user1": ["admin"],
            "auth0|user2": ["caretaker"],
        },
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 2
    assert result.errors == 0

    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|user1"))
    alice = res.scalar_one()
    assert alice.email == "alice@example.com"
    assert alice.role == UserRole.ADMIN
    assert alice.org_id == ORG_ID

    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|user2"))
    bob = res.scalar_one()
    assert bob.role == UserRole.CARETAKER


@pytest.mark.asyncio
async def test_sync_updates_existing_user_profile(async_session: AsyncSession, default_org):
    """Email, name, and role are synced for existing users."""
    # Pre-create user with old info
    user = User(
        auth0_sub="auth0|user1",
        email="old@example.com",
        name="Old Name",
        role=UserRole.VIEWER,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()

    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|user1", email="new@example.com", name="New Name")],
        user_roles={"auth0|user1": ["pm"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.updated == 1
    assert result.created == 0

    await async_session.refresh(user)
    assert user.email == "new@example.com"
    assert user.name == "New Name"
    assert user.role == UserRole.PM


@pytest.mark.asyncio
async def test_sync_uses_db_role_mappings(async_session: AsyncSession, default_org):
    """Role resolution uses RoleMapping table for custom group→role mappings."""
    # Create a role mapping: "AD_Managers" → PM
    mapping = RoleMapping(
        org_id=ORG_ID,
        external_group="ad_managers",
        role=UserRole.PM,
    )
    async_session.add(mapping)
    await async_session.flush()

    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|user1", email="mapped@example.com", name="Mapped")],
        user_roles={"auth0|user1": ["ad_managers"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 1
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|user1"))
    user = res.scalar_one()
    assert user.role == UserRole.PM


@pytest.mark.asyncio
async def test_sync_deactivates_missing_users(async_session: AsyncSession, default_org):
    """DB users not found in Auth0 get is_active=False."""
    # Pre-create a user that won't be in Auth0
    user = User(
        auth0_sub="auth0|gone",
        email="gone@example.com",
        name="Gone",
        role=UserRole.VIEWER,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()

    # Auth0 has no users
    fake_client = FakeAuth0Client(users=[])
    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.deactivated == 1
    await async_session.refresh(user)
    assert user.is_active is False


@pytest.mark.asyncio
async def test_sync_does_not_deactivate_dev_users(async_session: AsyncSession, default_org):
    """Users with dev| and scim| prefixed subs are never deactivated."""
    dev_user = User(
        auth0_sub="dev|local",
        email="dev@localhost",
        name="Dev",
        role=UserRole.ADMIN,
        org_id=ORG_ID,
        is_active=True,
    )
    scim_user = User(
        auth0_sub="scim|provisioned",
        email="scim@example.com",
        name="SCIM",
        role=UserRole.VIEWER,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add_all([dev_user, scim_user])
    await async_session.flush()

    fake_client = FakeAuth0Client(users=[])
    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.deactivated == 0
    await async_session.refresh(dev_user)
    await async_session.refresh(scim_user)
    assert dev_user.is_active is True
    assert scim_user.is_active is True


@pytest.mark.asyncio
async def test_sync_assigns_org_via_auth0_membership(
    async_session: AsyncSession, default_org, second_org
):
    """Org is assigned based on Auth0 organization membership."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|orguser", email="orguser@unknown.com", name="Org User")],
        user_roles={"auth0|orguser": ["viewer"]},
        organizations=[{"id": "org_auth0_second"}],
        org_members={"org_auth0_second": ["auth0|orguser"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 1
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|orguser"))
    user = res.scalar_one()
    assert user.org_id == ORG2_ID


@pytest.mark.asyncio
async def test_sync_assigns_org_via_email_domain(
    async_session: AsyncSession, default_org, second_org
):
    """Org is assigned by matching email domain when no Auth0 org membership."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|domuser", email="person@second.com", name="Domain User")],
        user_roles={"auth0|domuser": ["viewer"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 1
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|domuser"))
    user = res.scalar_one()
    assert user.org_id == ORG2_ID


@pytest.mark.asyncio
async def test_dry_run_does_not_create_users(async_session: AsyncSession, default_org):
    """Dry-run counts changes but doesn't actually write to DB."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|dry", email="dry@example.com", name="Dry")],
        user_roles={"auth0|dry": ["viewer"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session, dry_run=True)
    result = await syncer.sync()

    assert result.created == 1  # counted

    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|dry"))
    assert res.scalar_one_or_none() is None  # not actually created


@pytest.mark.asyncio
async def test_sync_reactivates_deactivated_user(async_session: AsyncSession, default_org):
    """A previously deactivated user is reactivated when seen in Auth0 again."""
    user = User(
        auth0_sub="auth0|comeback",
        email="comeback@example.com",
        name="Comeback",
        role=UserRole.VIEWER,
        org_id=ORG_ID,
        is_active=False,
    )
    async_session.add(user)
    await async_session.flush()

    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|comeback", email="comeback@example.com", name="Comeback")],
        user_roles={"auth0|comeback": ["viewer"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.reactivated == 1
    await async_session.refresh(user)
    assert user.is_active is True


@pytest.mark.asyncio
async def test_sync_is_idempotent(async_session: AsyncSession, default_org):
    """Running sync twice with the same data produces no changes on second run."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|idem", email="idem@example.com", name="Idem")],
        user_roles={"auth0|idem": ["viewer"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)

    # First run creates the user
    result1 = await syncer.sync()
    assert result1.created == 1

    # Second run: no changes
    result2 = await syncer.sync()
    assert result2.created == 0
    assert result2.updated == 0
    assert result2.deactivated == 0
    assert result2.reactivated == 0


@pytest.mark.asyncio
async def test_sync_no_roles_defaults_to_viewer(async_session: AsyncSession, default_org):
    """A user with no Auth0 roles gets the VIEWER role."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|norole", email="norole@example.com", name="No Role")],
        user_roles={},  # no roles for this user
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 1
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|norole"))
    user = res.scalar_one()
    assert user.role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_sync_uses_org_level_roles(async_session: AsyncSession, default_org):
    """Org-level roles (not just user-level) are used for role resolution."""
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|orgadmin", email="orgadmin@example.com", name="Org Admin")],
        user_roles={},  # no user-level roles
        organizations=[{"id": "org_auth0_default"}],
        org_members={"org_auth0_default": ["auth0|orgadmin"]},
        org_member_roles={"org_auth0_default": {"auth0|orgadmin": ["admin"]}},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.created == 1
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|orgadmin"))
    user = res.scalar_one()
    assert user.role == UserRole.ADMIN


@pytest.mark.asyncio
async def test_sync_skips_user_with_no_org(async_session: AsyncSession):
    """User is skipped when no organization can be determined (no default org)."""
    # Note: no default_org fixture — no orgs in DB at all
    fake_client = FakeAuth0Client(
        users=[Auth0User(user_id="auth0|orphan", email="orphan@nowhere.com", name="Orphan")],
        user_roles={"auth0|orphan": ["viewer"]},
    )

    syncer = Auth0Syncer(client=fake_client, session=async_session)
    result = await syncer.sync()

    assert result.skipped == 1
    assert result.created == 0
    res = await async_session.execute(select(User).where(User.auth0_sub == "auth0|orphan"))
    assert res.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
# API endpoint fixtures
# ---------------------------------------------------------------------------

API_ORG_ID = uuid.UUID("00000000-0000-4000-a000-000000000050")


@pytest_asyncio.fixture
async def api_org(async_session: AsyncSession) -> Organization:
    org = Organization(
        id=API_ORG_ID,
        name="API Org",
        slug="api-org",
        auth0_org_id="org_auth0_api",
        domain="api-org.com",
        tenant_status="active",
    )
    async_session.add(org)
    await async_session.flush()
    return org


@pytest_asyncio.fixture
async def admin_user(async_session: AsyncSession, api_org: Organization) -> User:
    user = User(
        auth0_sub="auth0|api-admin",
        email="admin@api-org.com",
        name="Admin",
        role=UserRole.ADMIN,
        org_id=api_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = api_org
    return user


@pytest_asyncio.fixture
async def pm_user(async_session: AsyncSession, api_org: Organization) -> User:
    user = User(
        auth0_sub="auth0|api-pm",
        email="pm@api-org.com",
        name="PM",
        role=UserRole.PM,
        org_id=api_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = api_org
    return user


@pytest_asyncio.fixture
async def caretaker_user(async_session: AsyncSession, api_org: Organization) -> User:
    user = User(
        auth0_sub="auth0|api-caretaker",
        email="caretaker@api-org.com",
        name="Caretaker",
        role=UserRole.CARETAKER,
        org_id=api_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = api_org
    return user


def _make_client(async_session: AsyncSession, user: User):
    """Helper: returns an AsyncClient with auth overridden to user."""

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    async def override_user():
        return user

    app.dependency_overrides[get_async_session] = override_get_session
    app.dependency_overrides[_get_current_user_core] = override_user

    return AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    )


# ---------------------------------------------------------------------------
# API endpoint tests — sync-users
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_endpoint_returns_counters(
    async_session: AsyncSession, admin_user: User, api_org: Organization
):
    """POST /organization/sync-users returns sync counters."""
    fake_client = FakeAuth0Client(
        users=[
            Auth0User(user_id="auth0|new1", email="new1@api-org.com", name="New 1"),
        ],
        user_roles={"auth0|new1": ["viewer"]},
        org_members={"org_auth0_api": ["auth0|new1"]},
    )

    from src.config import Settings
    fake_settings = Settings(
        auth0_domain="fake.auth0.com",
        auth0_client_secret="fake-secret",
        database_url="sqlite+aiosqlite:///:memory:",
    )

    with patch("src.config.get_settings", return_value=fake_settings), \
         patch("src.core.security.get_m2m_token", new_callable=AsyncMock, return_value="fake-token"), \
         patch("src.sync.auth0_sync.Auth0Client", return_value=fake_client):
        ac = _make_client(async_session, admin_user)
        try:
            resp = await ac.post("/api/v1/organization/sync-users")
        finally:
            await ac.aclose()
            app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 1
    assert data["errors"] == 0


@pytest.mark.asyncio
async def test_sync_endpoint_403_for_non_admin(
    async_session: AsyncSession, caretaker_user: User
):
    """POST /organization/sync-users returns 403 for non-admin users."""
    ac = _make_client(async_session, caretaker_user)
    try:
        resp = await ac.post("/api/v1/organization/sync-users")
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_sync_endpoint_503_when_auth0_not_configured(
    async_session: AsyncSession, admin_user: User
):
    """POST /organization/sync-users returns 503 when Auth0 not configured."""
    from src.config import Settings
    fake_settings = Settings(
        auth0_domain="",
        auth0_client_secret="",
        database_url="sqlite+aiosqlite:///:memory:",
    )
    with patch("src.config.get_settings", return_value=fake_settings):
        ac = _make_client(async_session, admin_user)
        try:
            resp = await ac.post("/api/v1/organization/sync-users")
        finally:
            await ac.aclose()
            app.dependency_overrides.clear()

    assert resp.status_code == 503


# ---------------------------------------------------------------------------
# API endpoint tests — users list
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_users_list_returns_org_users(
    async_session: AsyncSession, admin_user: User, pm_user: User, api_org: Organization
):
    """GET /organization/users returns users scoped to the org."""
    ac = _make_client(async_session, admin_user)
    try:
        resp = await ac.get("/api/v1/organization/users")
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    emails = [u["email"] for u in data["users"]]
    assert "admin@api-org.com" in emails
    assert "pm@api-org.com" in emails


@pytest.mark.asyncio
async def test_users_list_accessible_by_pm(
    async_session: AsyncSession, pm_user: User, admin_user: User, api_org: Organization
):
    """GET /organization/users is accessible by PM role."""
    ac = _make_client(async_session, pm_user)
    try:
        resp = await ac.get("/api/v1/organization/users")
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_users_list_403_for_caretaker(
    async_session: AsyncSession, caretaker_user: User
):
    """GET /organization/users returns 403 for caretaker role."""
    ac = _make_client(async_session, caretaker_user)
    try:
        resp = await ac.get("/api/v1/organization/users")
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 403
