"""Platform admin endpoints for organization management."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.platform_admin import (
    OrgCreateRequest,
    OrgListItem,
    OrgListResponse,
    OrgUpdateRequest,
)
from src.core.auth import PlatformAdminUser
from src.core.database import get_async_session
from src.models.building import Building
from src.models.organization import Organization, TenantStatus
from src.models.user import User

router = APIRouter(prefix="/admin/organizations", tags=["platform-admin"])


@router.get("", response_model=OrgListResponse)
async def list_organizations(
    _user: PlatformAdminUser,
    session: AsyncSession = Depends(get_async_session),
    tenant_status: str | None = Query(None),
    search: str | None = Query(None),
):
    """List all organizations with user and building counts."""
    user_count_sq = (
        select(func.count(User.id))
        .where(User.org_id == Organization.id)
        .correlate(Organization)
        .scalar_subquery()
        .label("user_count")
    )
    building_count_sq = (
        select(func.count(Building.id))
        .where(Building.org_id == Organization.id)
        .correlate(Organization)
        .scalar_subquery()
        .label("building_count")
    )

    stmt = select(Organization, user_count_sq, building_count_sq)

    if tenant_status:
        stmt = stmt.where(Organization.tenant_status == tenant_status)
    if search:
        stmt = stmt.where(Organization.name.ilike(f"%{search}%"))

    result = await session.execute(stmt)
    rows = result.all()

    items = []
    for row in rows:
        org = row[0]
        u_count = row[1] or 0
        b_count = row[2] or 0
        items.append(
            OrgListItem(
                id=org.id,
                name=org.name,
                slug=org.slug,
                domain=org.domain,
                tenant_status=org.tenant_status.value if hasattr(org.tenant_status, "value") else str(org.tenant_status),
                is_platform=org.is_platform,
                sso_enabled=org.auth0_org_id is not None,
                user_count=u_count,
                building_count=b_count,
                created_at=org.created_at,
                updated_at=org.updated_at,
            )
        )

    return OrgListResponse(items=items, total=len(items))


@router.post("", response_model=OrgListItem, status_code=201)
async def create_organization(
    body: OrgCreateRequest,
    _user: PlatformAdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new organization. Cannot create platform orgs."""
    # Check slug uniqueness
    existing = await session.execute(
        select(Organization).where(Organization.slug == body.slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Organization slug already exists")

    org = Organization(
        name=body.name,
        slug=body.slug,
        domain=body.domain,
        tenant_status=TenantStatus.PENDING,
        is_platform=False,
    )
    session.add(org)
    await session.commit()
    await session.refresh(org)

    return OrgListItem(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        tenant_status=org.tenant_status.value if hasattr(org.tenant_status, "value") else str(org.tenant_status),
        is_platform=org.is_platform,
        sso_enabled=org.auth0_org_id is not None,
        user_count=0,
        building_count=0,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.patch("/{org_id}", response_model=OrgListItem)
async def update_organization(
    org_id: uuid.UUID,
    body: OrgUpdateRequest,
    _user: PlatformAdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Update organization name, domain, or tenant_status."""
    result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if body.name is not None:
        org.name = body.name
    if body.domain is not None:
        org.domain = body.domain
    if body.tenant_status is not None:
        # Validate tenant_status is a valid enum value
        try:
            new_status = TenantStatus(body.tenant_status)
        except ValueError:
            valid = [s.value for s in TenantStatus]
            raise HTTPException(
                status_code=422,
                detail=f"Invalid tenant_status. Must be one of: {valid}",
            )
        org.tenant_status = new_status

    await session.commit()
    await session.refresh(org)

    # Get counts
    u_count_result = await session.execute(
        select(func.count(User.id)).where(User.org_id == org.id)
    )
    b_count_result = await session.execute(
        select(func.count(Building.id)).where(Building.org_id == org.id)
    )

    return OrgListItem(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        tenant_status=org.tenant_status.value if hasattr(org.tenant_status, "value") else str(org.tenant_status),
        is_platform=org.is_platform,
        sso_enabled=org.auth0_org_id is not None,
        user_count=u_count_result.scalar() or 0,
        building_count=b_count_result.scalar() or 0,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.post("/{org_id}/suspend", response_model=OrgListItem)
async def suspend_organization(
    org_id: uuid.UUID,
    _user: PlatformAdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Suspend an organization. Cannot suspend the platform org."""
    result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if org.is_platform:
        raise HTTPException(status_code=403, detail="Cannot suspend the platform organization")

    org.tenant_status = TenantStatus.SUSPENDED
    await session.commit()
    await session.refresh(org)

    # Get counts
    u_count_result = await session.execute(
        select(func.count(User.id)).where(User.org_id == org.id)
    )
    b_count_result = await session.execute(
        select(func.count(Building.id)).where(Building.org_id == org.id)
    )

    return OrgListItem(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        tenant_status=org.tenant_status.value if hasattr(org.tenant_status, "value") else str(org.tenant_status),
        is_platform=org.is_platform,
        sso_enabled=org.auth0_org_id is not None,
        user_count=u_count_result.scalar() or 0,
        building_count=b_count_result.scalar() or 0,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.post("/{org_id}/activate", response_model=OrgListItem)
async def activate_organization(
    org_id: uuid.UUID,
    _user: PlatformAdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Activate an organization."""
    result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.tenant_status = TenantStatus.ACTIVE
    await session.commit()
    await session.refresh(org)

    # Get counts
    u_count_result = await session.execute(
        select(func.count(User.id)).where(User.org_id == org.id)
    )
    b_count_result = await session.execute(
        select(func.count(Building.id)).where(Building.org_id == org.id)
    )

    return OrgListItem(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        tenant_status=org.tenant_status.value if hasattr(org.tenant_status, "value") else str(org.tenant_status),
        is_platform=org.is_platform,
        sso_enabled=org.auth0_org_id is not None,
        user_count=u_count_result.scalar() or 0,
        building_count=b_count_result.scalar() or 0,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )
