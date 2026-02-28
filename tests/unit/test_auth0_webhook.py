"""Tests for Auth0 organization webhook consumer."""

import uuid
from collections.abc import AsyncGenerator
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import Settings
from src.core.database import get_async_session
from src.main import app
from src.models.organization import Organization
from src.models.user import User, UserRole

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ORG_ID = uuid.UUID("00000000-0000-4000-a000-000000000070")
WEBHOOK_SECRET = "test-webhook-secret-123"


@pytest_asyncio.fixture
async def webhook_org(async_session: AsyncSession) -> Organization:
    org = Organization(
        id=ORG_ID,
        name="Webhook Org",
        slug="webhook-org",
        auth0_org_id="org_auth0_webhook",
        domain="webhook.com",
        tenant_status="active",
    )
    async_session.add(org)
    await async_session.flush()
    return org


def _make_webhook_client(async_session: AsyncSession, secret: str = WEBHOOK_SECRET):
    """Create an AsyncClient with session override and webhook auth header."""
    fake_settings = Settings(
        auth0_webhook_secret=secret,
        database_url="sqlite+aiosqlite:///:memory:",
    )

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = override_get_session

    return AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {secret}"},
    ), fake_settings


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_member_added_creates_user(
    async_session: AsyncSession, webhook_org: Organization
):
    """organization_member_added creates a new user with VIEWER role."""
    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_added",
                        "data": {
                            "organization_id": "org_auth0_webhook",
                            "user_id": "auth0|webhook-new",
                            "user_name": "newuser@webhook.com",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["processed"] == 1
    assert data["skipped"] == 0
    assert data["errors"] == 0

    result = await async_session.execute(
        select(User).where(User.auth0_sub == "auth0|webhook-new")
    )
    user = result.scalar_one()
    assert user.email == "newuser@webhook.com"
    assert user.role == UserRole.VIEWER
    assert user.org_id == ORG_ID
    assert user.is_active is True


@pytest.mark.asyncio
async def test_member_added_reactivates_inactive_user(
    async_session: AsyncSession, webhook_org: Organization
):
    """organization_member_added reactivates an existing inactive user."""
    user = User(
        auth0_sub="auth0|webhook-inactive",
        email="inactive@webhook.com",
        name="Inactive",
        role=UserRole.PM,
        org_id=ORG_ID,
        is_active=False,
    )
    async_session.add(user)
    await async_session.flush()

    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_added",
                        "data": {
                            "organization_id": "org_auth0_webhook",
                            "user_id": "auth0|webhook-inactive",
                            "user_name": "inactive@webhook.com",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["processed"] == 1

    await async_session.refresh(user)
    assert user.is_active is True


@pytest.mark.asyncio
async def test_member_removed_deactivates_user(
    async_session: AsyncSession, webhook_org: Organization
):
    """organization_member_removed deactivates the user."""
    user = User(
        auth0_sub="auth0|webhook-remove",
        email="remove@webhook.com",
        name="Remove",
        role=UserRole.PM,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()

    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_removed",
                        "data": {
                            "user_id": "auth0|webhook-remove",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["processed"] == 1

    await async_session.refresh(user)
    assert user.is_active is False


@pytest.mark.asyncio
async def test_role_added_updates_user_role(
    async_session: AsyncSession, webhook_org: Organization
):
    """organization_member_role_added updates the user's role."""
    user = User(
        auth0_sub="auth0|webhook-role",
        email="role@webhook.com",
        name="Role User",
        role=UserRole.VIEWER,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()

    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_role_added",
                        "data": {
                            "organization_id": "org_auth0_webhook",
                            "user_id": "auth0|webhook-role",
                            "role_name": "admin",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["processed"] == 1

    await async_session.refresh(user)
    assert user.role == UserRole.ADMIN


@pytest.mark.asyncio
async def test_role_removed_downgrades_to_viewer(
    async_session: AsyncSession, webhook_org: Organization
):
    """organization_member_role_removed downgrades to VIEWER when role matches."""
    user = User(
        auth0_sub="auth0|webhook-downgrade",
        email="downgrade@webhook.com",
        name="Downgrade User",
        role=UserRole.PM,
        org_id=ORG_ID,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()

    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_role_removed",
                        "data": {
                            "user_id": "auth0|webhook-downgrade",
                            "role_name": "pm",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["processed"] == 1

    await async_session.refresh(user)
    assert user.role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_missing_auth_returns_401(async_session: AsyncSession):
    """Missing or wrong bearer token returns 401."""
    fake_settings = Settings(
        auth0_webhook_secret=WEBHOOK_SECRET,
        database_url="sqlite+aiosqlite:///:memory:",
    )

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = override_get_session

    # No auth header
    ac_no_auth = AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    )
    # Wrong secret
    ac_wrong = AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": "Bearer wrong-secret"},
    )
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp_no_auth = await ac_no_auth.post(
                "/api/v1/webhooks/auth0", json=[]
            )
            resp_wrong = await ac_wrong.post(
                "/api/v1/webhooks/auth0", json=[]
            )
    finally:
        await ac_no_auth.aclose()
        await ac_wrong.aclose()
        app.dependency_overrides.clear()

    assert resp_no_auth.status_code == 401
    assert resp_wrong.status_code == 401


@pytest.mark.asyncio
async def test_unconfigured_secret_returns_401(async_session: AsyncSession):
    """Empty webhook secret rejects all requests."""
    fake_settings = Settings(
        auth0_webhook_secret="",
        database_url="sqlite+aiosqlite:///:memory:",
    )

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = override_get_session

    ac = AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": "Bearer anything"},
    )
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post("/api/v1/webhooks/auth0", json=[])
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_unknown_org_id_skipped(
    async_session: AsyncSession, webhook_org: Organization
):
    """Events with unknown org ID are skipped (not errors)."""
    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "organization_member_added",
                        "data": {
                            "organization_id": "org_nonexistent",
                            "user_id": "auth0|orphan",
                            "user_name": "orphan@nowhere.com",
                        },
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["processed"] == 0
    assert data["skipped"] == 1
    assert data["errors"] == 0


@pytest.mark.asyncio
async def test_unknown_event_type_skipped(
    async_session: AsyncSession, webhook_org: Organization
):
    """Unknown event types are skipped."""
    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post(
                "/api/v1/webhooks/auth0",
                json=[
                    {
                        "type": "some_other_event",
                        "data": {},
                    }
                ],
            )
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["processed"] == 0
    assert data["skipped"] == 1
    assert data["errors"] == 0


@pytest.mark.asyncio
async def test_empty_body_returns_200(
    async_session: AsyncSession, webhook_org: Organization
):
    """Empty event array returns 200 with all zeroes."""
    ac, fake_settings = _make_webhook_client(async_session)
    try:
        with patch("src.api.v1.endpoints.auth0_webhook.get_settings", return_value=fake_settings):
            resp = await ac.post("/api/v1/webhooks/auth0", json=[])
    finally:
        await ac.aclose()
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["processed"] == 0
    assert data["skipped"] == 0
    assert data["errors"] == 0
