"""Notification center endpoints — in-app notification history."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select, update

from src.api.v1.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)
from src.core.auth import CurrentUser
from src.core.dependencies import DbSession
from src.models.notification import Notification

router = APIRouter(prefix="/notification-center", tags=["notification-center"])


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    session: DbSession,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    type: str | None = Query(None, description="Filter by notification type"),
    is_read: bool | None = Query(None, description="Filter by read status"),
) -> NotificationListResponse:
    """Paginated notifications for the current user, newest first."""
    base = select(Notification).where(
        Notification.user_id == current_user.id,
        Notification.org_id == current_user.org_id,
    )
    if type is not None:
        base = base.where(Notification.type == type)
    if is_read is not None:
        base = base.where(Notification.is_read == is_read)

    # Total count
    total = await session.scalar(
        select(func.count()).select_from(base.subquery())
    ) or 0

    # Unread count (always unfiltered for badge)
    unread_count = await session.scalar(
        select(func.count()).select_from(
            select(Notification.id).where(
                Notification.user_id == current_user.id,
                Notification.org_id == current_user.org_id,
                Notification.is_read == False,  # noqa: E712
            ).subquery()
        )
    ) or 0

    # Paginated results
    offset = (page - 1) * page_size
    result = await session.execute(
        base.order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = result.scalars().all()

    return NotificationListResponse(
        items=[NotificationResponse.model_validate(n) for n in items],
        total=total,
        page=page,
        page_size=page_size,
        unread_count=unread_count,
    )


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    session: DbSession,
    current_user: CurrentUser,
    notification_id: UUID,
) -> NotificationResponse:
    """Mark a single notification as read (ownership verified)."""
    result = await session.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    notif.is_read = True
    await session.flush()
    return NotificationResponse.model_validate(notif)


@router.patch("/read-all")
async def mark_all_read(
    session: DbSession,
    current_user: CurrentUser,
):
    """Mark all notifications as read for the current user."""
    await session.execute(
        update(Notification)
        .where(
            Notification.user_id == current_user.id,
            Notification.org_id == current_user.org_id,
            Notification.is_read == False,  # noqa: E712
        )
        .values(is_read=True)
    )
    await session.flush()
    return {"status": "ok"}


@router.get("/unread-count", response_model=UnreadCountResponse)
async def get_unread_count(
    session: DbSession,
    current_user: CurrentUser,
) -> UnreadCountResponse:
    """Return the number of unread notifications for the current user."""
    count = await session.scalar(
        select(func.count()).select_from(
            select(Notification.id).where(
                Notification.user_id == current_user.id,
                Notification.org_id == current_user.org_id,
                Notification.is_read == False,  # noqa: E712
            ).subquery()
        )
    ) or 0
    return UnreadCountResponse(unread_count=count)
