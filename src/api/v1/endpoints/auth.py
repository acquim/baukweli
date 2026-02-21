"""Auth discovery and profile endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.auth import DiscoverRequest, DiscoverResponse, MeResponse
from src.core.auth import CurrentUserAnyStatus
from src.core.database import get_async_session
from src.models.inspector import Inspector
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


@router.get("/me", response_model=MeResponse)
async def get_me(
    current_user: CurrentUserAnyStatus,
    session: AsyncSession = Depends(get_async_session),
) -> MeResponse:
    """Return the current authenticated user's profile.

    Also resolves inspector_id by matching user email to an inspector record.
    """
    inspector_id = None
    result = await session.execute(
        select(Inspector.id).where(
            Inspector.email == current_user.email,
            Inspector.org_id == current_user.org_id,
        )
    )
    inspector = result.scalar_one_or_none()
    if inspector:
        inspector_id = inspector

    org = current_user.organization
    return MeResponse(
        user_id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role.value,
        org_id=current_user.org_id,
        org_name=org.name,
        inspector_id=inspector_id,
        tenant_status=org.tenant_status,
        is_platform_user=getattr(org, "is_platform", False),
    )
