"""WebSocket endpoint for real-time event push."""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.config import get_settings
from src.core.database import AsyncSessionLocal
from src.models.user import User
from src.services.ws_manager import ws_manager

_log = logging.getLogger(__name__)

router = APIRouter()


async def _authenticate_ws(token: str) -> User | None:
    """Verify JWT and return the User, or None on failure.

    Mirrors get_current_user() logic from src/core/auth.py, adapted for
    WebSocket context (no FastAPI Depends).
    """
    settings = get_settings()

    if not settings.auth_enabled:
        # Dev mode: try to resolve real user, fall back to dev user
        from src.core.auth import (
            _resolve_user_from_token_unverified,
            _get_or_create_dev_user,
        )

        async with AsyncSessionLocal() as session:
            user = await _resolve_user_from_token_unverified(token, session)
            if user:
                return user
            user = await _get_or_create_dev_user(session)
            await session.commit()
            return user

    # Production: verify JWT signature
    try:
        from src.core.security import verify_token

        payload = verify_token(token)
    except Exception:
        _log.warning("WS auth failed: invalid token")
        return None

    auth0_sub: str = payload.get("sub", "")
    if not auth0_sub:
        return None

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User)
            .options(selectinload(User.organization))
            .where(User.auth0_sub == auth0_sub)
        )
        user = result.scalar_one_or_none()
        if user and not user.is_active:
            return None
        return user


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(default=""),
):
    """WebSocket endpoint for real-time events.

    Auth via ?token=<JWT>. On connect, registers with the connection
    manager. Server pushes events; client sends periodic "ping" for
    keep-alive (server responds "pong").
    """
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    user = await _authenticate_ws(token)
    if user is None:
        await websocket.close(code=4003, reason="Authentication failed")
        return

    await ws_manager.connect(user.id, websocket)

    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    except Exception:
        _log.debug("WS error for user=%s", user.id, exc_info=True)
    finally:
        ws_manager.disconnect(user.id, websocket)
