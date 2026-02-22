"""Notification service for creating and broadcasting in-app notifications."""

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification
from src.models.user import User, UserRole

logger = logging.getLogger(__name__)


async def create_notification(
    session: AsyncSession,
    *,
    user_id: UUID,
    org_id: UUID,
    type: str,
    title: str,
    body: str | None = None,
    data: dict[str, Any] | None = None,
) -> Notification:
    """Create a notification for a single user and push via WebSocket."""
    notif = Notification(
        user_id=user_id,
        org_id=org_id,
        type=type,
        title=title,
        body=body,
        data=data,
    )
    session.add(notif)
    await session.flush()

    # Fire WebSocket event (best-effort)
    try:
        from src.services.ws_manager import ws_manager

        await ws_manager.send_to_user(user_id, {
            "event_type": "notification",
            "notification_id": str(notif.id),
            "type": type,
            "title": title,
        })
    except Exception:
        logger.debug("WS push failed for user %s", user_id)

    return notif


async def create_notification_for_role(
    session: AsyncSession,
    *,
    org_id: UUID,
    role: UserRole,
    type: str,
    title: str,
    body: str | None = None,
    data: dict[str, Any] | None = None,
) -> list[Notification]:
    """Create a notification for every user with the given role (or higher) in an org."""
    from src.core.auth import _ROLE_LEVEL

    target_level = _ROLE_LEVEL.get(role, 99)
    result = await session.execute(
        select(User).where(
            User.org_id == org_id,
            User.is_active == True,  # noqa: E712
        )
    )
    users = result.scalars().all()

    notifications = []
    for user in users:
        user_level = _ROLE_LEVEL.get(user.role, 99)
        if user_level <= target_level:
            notif = await create_notification(
                session,
                user_id=user.id,
                org_id=org_id,
                type=type,
                title=title,
                body=body,
                data=data,
            )
            notifications.append(notif)

    return notifications
