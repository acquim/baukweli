"""Tests for Auth0 → DB sync service."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
    ) -> None:
        self._users = users or []
        self._user_roles = user_roles or {}
        self._organizations = organizations or []
        self._org_members = org_members or {}

    async def list_users(self) -> list[Auth0User]:
        return list(self._users)

    async def get_user_roles(self, user_id: str) -> list[str]:
        return self._user_roles.get(user_id, [])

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
