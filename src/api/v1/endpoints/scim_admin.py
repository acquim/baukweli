"""SCIM token administration endpoints."""

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.scim import (
    ScimTokenCreateRequest,
    ScimTokenCreateResponse,
    ScimTokenInfo,
    ScimTokenListResponse,
)
from src.core.auth import AdminUser, is_platform_user
from src.core.database import get_async_session
from src.core.scim_auth import generate_token, hash_token
from src.models.scim_token import ScimToken

router = APIRouter(prefix="/scim-admin", tags=["scim-admin"])


@router.post("/tokens", response_model=ScimTokenCreateResponse, status_code=201)
async def create_scim_token(
    request: ScimTokenCreateRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> ScimTokenCreateResponse:
    """Generate a new SCIM bearer token for the admin's organization.

    The plaintext token is returned only once in this response.
    Maximum 2 active tokens per organization for zero-downtime rotation.
    """
    org_id = current_user.org_id

    # Check max 2 active tokens
    result = await session.execute(
        select(ScimToken).where(
            ScimToken.org_id == org_id,
            ScimToken.is_active.is_(True),
        )
    )
    active_tokens = result.scalars().all()
    if len(active_tokens) >= 2:
        raise HTTPException(
            status_code=409,
            detail="Maximum 2 active SCIM tokens per organization. Revoke an existing token first.",
        )

    raw_token = generate_token()
    expires_at = None
    if request.expires_in_days is not None:
        expires_at = datetime.utcnow() + timedelta(days=request.expires_in_days)

    token = ScimToken(
        org_id=org_id,
        token_hash=hash_token(raw_token),
        description=request.description,
        is_active=True,
        expires_at=expires_at,
    )
    session.add(token)
    await session.flush()

    return ScimTokenCreateResponse(
        id=token.id,
        token=raw_token,
        description=token.description,
        expires_at=token.expires_at,
        created_at=token.created_at,
    )


@router.get("/tokens", response_model=ScimTokenListResponse)
async def list_scim_tokens(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: UUID | None = Query(None, description="View another org (platform users only)"),
) -> ScimTokenListResponse:
    """List all SCIM tokens for the admin's organization."""
    org_id = current_user.org_id
    if scope_org_id and is_platform_user(current_user):
        org_id = scope_org_id

    result = await session.execute(
        select(ScimToken)
        .where(ScimToken.org_id == org_id)
        .order_by(ScimToken.created_at.desc())
    )
    tokens = result.scalars().all()

    return ScimTokenListResponse(
        tokens=[
            ScimTokenInfo(
                id=t.id,
                description=t.description,
                is_active=t.is_active,
                expires_at=t.expires_at,
                created_at=t.created_at,
                last_used_at=t.last_used_at,
            )
            for t in tokens
        ]
    )


@router.delete("/tokens/{token_id}", status_code=204)
async def revoke_scim_token(
    token_id: UUID,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> JSONResponse:
    """Revoke a SCIM token (set is_active=False)."""
    result = await session.execute(
        select(ScimToken).where(
            ScimToken.id == token_id,
            ScimToken.org_id == current_user.org_id,
        )
    )
    token = result.scalar_one_or_none()
    if not token:
        raise HTTPException(status_code=404, detail="Token not found")

    token.is_active = False
    await session.flush()

    return JSONResponse(status_code=204, content=None)
