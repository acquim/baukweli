"""FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.auth import (
    AdminUser,
    AuditorUser,
    CaretakerUser,
    CurrentOrg,
    CurrentUser,
    InspectorUser,
    ManagerUser,
    PMUser,
    get_current_org,
    get_current_user,
)
from src.core.database import get_async_session

# Type alias for database session dependency
DbSession = Annotated[AsyncSession, Depends(get_async_session)]

__all__ = [
    "AdminUser",
    "AuditorUser",
    "CaretakerUser",
    "CurrentOrg",
    "CurrentUser",
    "DbSession",
    "InspectorUser",
    "ManagerUser",
    "PMUser",
    "get_current_org",
    "get_current_user",
]
