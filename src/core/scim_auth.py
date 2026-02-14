"""SCIM bearer token authentication dependency."""

import hashlib
import secrets
from datetime import datetime

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_async_session
from src.models.organization import Organization
from src.models.scim_token import ScimToken

_scim_bearer = HTTPBearer(auto_error=True)


def hash_token(raw_token: str) -> str:
    """SHA-256 hash a raw SCIM token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_token() -> str:
    """Generate a cryptographically secure random token (48 bytes, hex-encoded)."""
    return secrets.token_hex(48)


async def get_scim_org(
    credentials: HTTPAuthorizationCredentials = Depends(_scim_bearer),
    session: AsyncSession = Depends(get_async_session),
) -> Organization:
    """Authenticate a SCIM request and return the associated Organization.

    Hashes the bearer token, looks up a matching active ScimToken,
    checks expiry, and returns the associated Organization.
    """
    token_digest = hash_token(credentials.credentials)

    result = await session.execute(
        select(ScimToken).where(
            ScimToken.token_hash == token_digest,
            ScimToken.is_active.is_(True),
        )
    )
    scim_token = result.scalar_one_or_none()

    if scim_token is None:
        raise HTTPException(status_code=401, detail="Invalid SCIM token")

    if scim_token.expires_at and scim_token.expires_at < datetime.utcnow():
        raise HTTPException(status_code=401, detail="SCIM token expired")

    # Track last usage time
    scim_token.last_used_at = datetime.utcnow()

    result = await session.execute(
        select(Organization).where(Organization.id == scim_token.org_id)
    )
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(status_code=401, detail="Organization not found")

    return org
