"""FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_async_session

# Type alias for database session dependency
DbSession = Annotated[AsyncSession, Depends(get_async_session)]
