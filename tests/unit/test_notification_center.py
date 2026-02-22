"""Tests for notification center endpoints."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification


@pytest_asyncio.fixture
async def notifications(async_session: AsyncSession, test_user, test_org):
    """Create sample notifications for the test user."""
    notifs = []
    for i in range(5):
        n = Notification(
            user_id=test_user.id,
            org_id=test_org.id,
            type="sla_breach" if i < 3 else "dispatch_created",
            title=f"Test notification {i}",
            body=f"Body {i}",
            data={"ticket_id": str(uuid.uuid4())},
            is_read=i >= 3,  # first 3 unread, last 2 read
        )
        async_session.add(n)
        notifs.append(n)
    await async_session.flush()
    return notifs


@pytest.mark.asyncio
async def test_list_notifications(auth_client: AsyncClient, notifications):
    resp = await auth_client.get("/api/v1/notification-center")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert data["unread_count"] == 3
    assert len(data["items"]) == 5


@pytest.mark.asyncio
async def test_list_filter_by_type(auth_client: AsyncClient, notifications):
    resp = await auth_client.get("/api/v1/notification-center?type=sla_breach")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    for item in data["items"]:
        assert item["type"] == "sla_breach"


@pytest.mark.asyncio
async def test_list_filter_by_read(auth_client: AsyncClient, notifications):
    resp = await auth_client.get("/api/v1/notification-center?is_read=false")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3


@pytest.mark.asyncio
async def test_mark_notification_read(auth_client: AsyncClient, notifications):
    unread = [n for n in notifications if not n.is_read][0]
    resp = await auth_client.patch(f"/api/v1/notification-center/{unread.id}/read")
    assert resp.status_code == 200
    assert resp.json()["is_read"] is True


@pytest.mark.asyncio
async def test_mark_notification_read_not_found(auth_client: AsyncClient, notifications):
    fake_id = uuid.uuid4()
    resp = await auth_client.patch(f"/api/v1/notification-center/{fake_id}/read")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_mark_all_read(auth_client: AsyncClient, notifications):
    resp = await auth_client.patch("/api/v1/notification-center/read-all")
    assert resp.status_code == 200

    # Verify unread count is now 0
    count_resp = await auth_client.get("/api/v1/notification-center/unread-count")
    assert count_resp.json()["unread_count"] == 0


@pytest.mark.asyncio
async def test_unread_count(auth_client: AsyncClient, notifications):
    resp = await auth_client.get("/api/v1/notification-center/unread-count")
    assert resp.status_code == 200
    assert resp.json()["unread_count"] == 3


@pytest.mark.asyncio
async def test_org_scoping(
    async_session: AsyncSession, test_org, test_user, make_auth_client, notifications
):
    """Notifications from another org should not be visible."""
    from src.models.organization import Organization
    from src.models.user import User, UserRole

    other_org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000070"),
        name="Other Org",
        slug="other-org",
    )
    async_session.add(other_org)
    await async_session.flush()

    other_user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000071"),
        auth0_sub="test|other",
        email="other@example.com",
        name="Other User",
        role=UserRole.ADMIN,
        org_id=other_org.id,
        is_active=True,
    )
    async_session.add(other_user)
    await async_session.flush()
    other_user.organization = other_org

    client = await make_auth_client(other_user)
    resp = await client.get("/api/v1/notification-center")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


@pytest.mark.asyncio
async def test_ownership_check(
    async_session: AsyncSession, test_org, make_auth_client, notifications
):
    """A different user in the same org cannot mark another user's notification as read."""
    from src.models.user import User, UserRole

    other_user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000072"),
        auth0_sub="test|other2",
        email="other2@example.com",
        name="Other User 2",
        role=UserRole.ADMIN,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(other_user)
    await async_session.flush()
    other_user.organization = test_org

    client = await make_auth_client(other_user)
    unread = [n for n in notifications if not n.is_read][0]
    resp = await client.patch(f"/api/v1/notification-center/{unread.id}/read")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_pagination(auth_client: AsyncClient, notifications):
    resp = await auth_client.get("/api/v1/notification-center?page=1&page_size=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 2
    assert data["total"] == 5
