"""Push notification token registration endpoint."""

from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.auth import CurrentUser
from src.core.database import get_async_session

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PushTokenRequest(BaseModel):
    token: str


@router.post("/push-token")
async def register_push_token(
    request: PushTokenRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Store the user's Expo push token for receiving notifications."""
    current_user.expo_push_token = request.token
    await session.flush()
    return {"status": "ok"}
