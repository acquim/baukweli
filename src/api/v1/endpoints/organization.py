"""Organization settings endpoints."""

from fastapi import APIRouter

from src.api.v1.schemas.organization import OrganizationResponse, OrganizationUpdateRequest
from src.core.auth import AdminUser

router = APIRouter(prefix="/organization", tags=["organization"])


@router.get("", response_model=OrganizationResponse)
async def get_organization(current_user: AdminUser) -> OrganizationResponse:
    """Return the current user's organization details."""
    org = current_user.organization
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        auth0_org_id=org.auth0_org_id,
        sso_enabled=org.auth0_org_id is not None,
        tenant_status=org.tenant_status,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.patch("", response_model=OrganizationResponse)
async def update_organization(
    body: OrganizationUpdateRequest,
    current_user: AdminUser,
) -> OrganizationResponse:
    """Partial update of organization name and/or domain."""
    org = current_user.organization

    if body.name is not None:
        org.name = body.name
    if body.domain is not None:
        org.domain = body.domain

    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        domain=org.domain,
        auth0_org_id=org.auth0_org_id,
        sso_enabled=org.auth0_org_id is not None,
        tenant_status=org.tenant_status,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )
