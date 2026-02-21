"""Organization settings and SSO wizard endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.organization import OrganizationResponse, OrganizationUpdateRequest
from src.api.v1.schemas.sso import (
    ConnectionConfigRequest,
    ConnectionConfigResponse,
    DomainCheckRequest,
    DomainCheckResponse,
    DomainClaimRequest,
    DomainClaimResponse,
    SsoActivateResponse,
    SsoResetResponse,
    SsoWizardStatusResponse,
    TestConnectionResponse,
)
from src.core.auth import AdminUser, is_platform_user, require_tenant_user
from src.core.database import get_async_session
from src.models.organization import Organization
from src.services.sso.service import get_sso_service

router = APIRouter(prefix="/organization", tags=["organization"])


# ---------------------------------------------------------------------------
# Existing org CRUD
# ---------------------------------------------------------------------------

@router.get("", response_model=OrganizationResponse)
async def get_organization(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None, description="View another org (platform users only)"),
) -> OrganizationResponse:
    """Return organization details.

    Platform users can pass scope_org_id to view another org's settings.
    Regular users always see their own org.
    """
    org = current_user.organization

    if scope_org_id and is_platform_user(current_user):
        result = await session.execute(
            select(Organization).where(Organization.id == scope_org_id)
        )
        scoped_org = result.scalar_one_or_none()
        if scoped_org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        org = scoped_org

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
    """Partial update of organization name and/or domain.

    Platform admins can edit their own org. The tenant guard only
    blocks platform users from writing to *other* orgs' data.
    """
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


# ---------------------------------------------------------------------------
# SSO Wizard
# ---------------------------------------------------------------------------

@router.get("/sso/status", response_model=SsoWizardStatusResponse)
async def get_sso_status(current_user: AdminUser) -> SsoWizardStatusResponse:
    """Return current SSO wizard state from organization settings."""
    svc = get_sso_service()
    data = svc.get_status(current_user.organization)
    return SsoWizardStatusResponse(**data)


@router.post("/sso/check-domain", response_model=DomainCheckResponse)
async def check_domain(
    body: DomainCheckRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> DomainCheckResponse:
    """Check whether a domain is available for claiming."""
    svc = get_sso_service()
    result = await svc.check_domain(session, body.domain, current_user.organization.id)
    return DomainCheckResponse(
        available=result["available"],
        current_org_domain=current_user.organization.domain,
        message=result["message"],
    )


@router.post("/sso/claim-domain", response_model=DomainClaimResponse)
async def claim_domain(
    body: DomainClaimRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> DomainClaimResponse:
    """Claim a domain and create Auth0 organization."""
    require_tenant_user(current_user)
    svc = get_sso_service()
    result = await svc.claim_domain(session, current_user.organization, body.domain)
    if not result.get("available", True):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=result["message"],
        )
    # Flush to ensure auth0_org_id and settings are written to DB
    await session.flush()
    return DomainClaimResponse(**result)


@router.post("/sso/connection", response_model=ConnectionConfigResponse)
async def configure_connection(
    body: ConnectionConfigRequest,
    current_user: AdminUser,
) -> ConnectionConfigResponse:
    """Store IdP connection configuration."""
    require_tenant_user(current_user)
    org = current_user.organization
    if not org.auth0_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Domain must be claimed before configuring a connection",
        )
    svc = get_sso_service()
    config = body.model_dump(exclude={"idp_type"}, exclude_none=True)
    result = await svc.configure_connection(org, body.idp_type.value, config)
    return ConnectionConfigResponse(**result)


@router.post("/sso/test", response_model=TestConnectionResponse)
async def test_connection(current_user: AdminUser) -> TestConnectionResponse:
    """Test the currently configured SSO connection."""
    require_tenant_user(current_user)
    svc = get_sso_service()
    result = await svc.test_connection(current_user.organization)
    return TestConnectionResponse(**result)


@router.post("/sso/activate", response_model=SsoActivateResponse)
async def activate_sso(current_user: AdminUser) -> SsoActivateResponse:
    """Finalize SSO setup — mark as active."""
    require_tenant_user(current_user)
    org = current_user.organization
    sso = (org.settings or {}).get("sso", {})
    if sso.get("wizard_step") not in ("tested", "connection_configured", "mappings_done"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SSO connection must be configured and tested before activation",
        )
    svc = get_sso_service()
    result = await svc.activate(org)
    return SsoActivateResponse(**result)


@router.delete("/sso", response_model=SsoResetResponse)
async def reset_sso(current_user: AdminUser) -> SsoResetResponse:
    """Reset SSO configuration so the wizard can restart."""
    require_tenant_user(current_user)
    svc = get_sso_service()
    result = await svc.reset(current_user.organization)
    return SsoResetResponse(**result)
