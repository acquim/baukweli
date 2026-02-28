"""Auth0 organization webhook consumer.

Receives Auth0 Log Streaming events for org membership changes
and upserts/deactivates users in real-time.
"""

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.core.auth import resolve_role
from src.core.database import get_async_session
from src.models.organization import Organization
from src.models.user import User, UserRole

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_log = logging.getLogger("auth0_webhook")

# Auth0 Log Streaming event types we handle
_MEMBER_ADDED = "organization_member_added"
_MEMBER_REMOVED = "organization_member_removed"
_ROLE_ADDED = "organization_member_role_added"
_ROLE_REMOVED = "organization_member_role_removed"

_HANDLED_TYPES = {_MEMBER_ADDED, _MEMBER_REMOVED, _ROLE_ADDED, _ROLE_REMOVED}


def _verify_webhook_secret(authorization: str | None = Header(None)) -> None:
    """Verify the Bearer token matches the configured webhook secret."""
    settings = get_settings()
    if not settings.auth0_webhook_secret:
        raise HTTPException(status_code=401, detail="Webhook secret not configured")

    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    if parts[1] != settings.auth0_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


@router.post("/auth0")
async def handle_auth0_webhook(
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    _auth: None = Depends(_verify_webhook_secret),
):
    """Consume Auth0 Log Streaming events for organization membership changes."""
    body = await request.json()

    # Auth0 Log Streaming sends an array of log entries
    events: list[dict] = body if isinstance(body, list) else []

    processed = 0
    skipped = 0
    errors = 0

    for event in events:
        event_type = event.get("type", "")
        if event_type not in _HANDLED_TYPES:
            skipped += 1
            continue

        try:
            data = event.get("data", {})
            if event_type == _MEMBER_ADDED:
                await _handle_member_added(session, data)
            elif event_type == _MEMBER_REMOVED:
                await _handle_member_removed(session, data)
            elif event_type == _ROLE_ADDED:
                await _handle_role_added(session, data)
            elif event_type == _ROLE_REMOVED:
                await _handle_role_removed(session, data)
            processed += 1
        except _SkipEvent as exc:
            _log.info("Skipping event %s: %s", event_type, exc)
            skipped += 1
        except Exception:
            _log.exception("Error processing event %s", event_type)
            errors += 1

    await session.flush()

    return {"processed": processed, "skipped": skipped, "errors": errors}


class _SkipEvent(Exception):
    """Raised when an event should be skipped (e.g. unknown org)."""


async def _find_org(session: AsyncSession, auth0_org_id: str) -> Organization:
    """Find org by Auth0 org ID or raise _SkipEvent."""
    result = await session.execute(
        select(Organization).where(Organization.auth0_org_id == auth0_org_id)
    )
    org = result.scalar_one_or_none()
    if org is None:
        raise _SkipEvent(f"Unknown org {auth0_org_id}")
    return org


async def _find_user(session: AsyncSession, auth0_user_id: str) -> User | None:
    """Find user by Auth0 sub."""
    result = await session.execute(
        select(User).where(User.auth0_sub == auth0_user_id)
    )
    return result.scalar_one_or_none()


async def _handle_member_added(session: AsyncSession, data: dict) -> None:
    """Handle organization_member_added: create or reactivate user."""
    auth0_org_id = data.get("organization_id", "")
    auth0_user_id = data.get("user_id", "")
    user_email = data.get("user_name", "")

    org = await _find_org(session, auth0_org_id)
    user = await _find_user(session, auth0_user_id)

    if user is None:
        user = User(
            auth0_sub=auth0_user_id,
            email=user_email,
            name=user_email,
            role=UserRole.VIEWER,
            org_id=org.id,
            is_active=True,
        )
        session.add(user)
        _log.info("Created user %s for org %s", auth0_user_id, org.slug)
    else:
        if not user.is_active:
            user.is_active = True
            _log.info("Reactivated user %s", auth0_user_id)
        if user.org_id != org.id:
            user.org_id = org.id
            _log.info("Moved user %s to org %s", auth0_user_id, org.slug)


async def _handle_member_removed(session: AsyncSession, data: dict) -> None:
    """Handle organization_member_removed: deactivate user."""
    auth0_user_id = data.get("user_id", "")
    user = await _find_user(session, auth0_user_id)
    if user is None:
        raise _SkipEvent(f"Unknown user {auth0_user_id}")
    user.is_active = False
    _log.info("Deactivated user %s", auth0_user_id)


async def _handle_role_added(session: AsyncSession, data: dict) -> None:
    """Handle organization_member_role_added: update user role."""
    auth0_user_id = data.get("user_id", "")
    role_name = data.get("role_name", "")
    auth0_org_id = data.get("organization_id", "")

    org = await _find_org(session, auth0_org_id)
    user = await _find_user(session, auth0_user_id)
    if user is None:
        raise _SkipEvent(f"Unknown user {auth0_user_id}")

    resolved = await resolve_role(session, org.id, [role_name], role_name)
    user.role = resolved
    _log.info("Updated user %s role to %s", auth0_user_id, resolved.value)


async def _handle_role_removed(session: AsyncSession, data: dict) -> None:
    """Handle organization_member_role_removed: downgrade to VIEWER if matching."""
    auth0_user_id = data.get("user_id", "")
    role_name = data.get("role_name", "")

    user = await _find_user(session, auth0_user_id)
    if user is None:
        raise _SkipEvent(f"Unknown user {auth0_user_id}")

    # Only downgrade if the removed role matches the user's current role
    try:
        removed_role = UserRole(role_name.lower())
    except ValueError:
        removed_role = None

    if removed_role is not None and user.role == removed_role:
        user.role = UserRole.VIEWER
        _log.info("Downgraded user %s to VIEWER", auth0_user_id)
