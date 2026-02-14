"""Auth discovery endpoint for identifier-first login."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.auth import DiscoverRequest, DiscoverResponse
from src.core.database import get_async_session
from src.models.organization import Organization

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/discover", response_model=DiscoverResponse)
async def discover_tenant(
    request: DiscoverRequest,
    session: AsyncSession = Depends(get_async_session),
) -> DiscoverResponse:
    """Public endpoint: look up an organization by email domain.

    If the email domain matches an Organization with auth0_org_id set,
    returns sso=True and the auth0_org_id for the client to redirect.
    Otherwise returns sso=False for standard login.
    """
    domain = request.email.split("@")[1].lower()

    result = await session.execute(
        select(Organization).where(
            func.lower(Organization.domain) == domain,
            Organization.auth0_org_id.isnot(None),
        )
    )
    org = result.scalar_one_or_none()

    if org:
        return DiscoverResponse(
            sso=True,
            organization_name=org.name,
            auth0_org_id=org.auth0_org_id,
        )

    return DiscoverResponse(sso=False)
