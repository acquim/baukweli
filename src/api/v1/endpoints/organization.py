"""Organization settings and SSO wizard endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.organization import (
    OrganizationResponse,
    OrganizationUpdateRequest,
    OrgUserItem,
    OrgUsersResponse,
    UserSyncResponse,
    VendorGovernanceSettings,
    VendorGovernanceUpdateRequest,
    WebhookConfig,
    WebhookSettings,
    WebhookSettingsUpdate,
    WebhookTestRequest,
)
from src.api.v1.schemas.digest import DigestSettings, DigestSettingsUpdate
from src.api.v1.schemas.sla import SlaSettingsUpdateRequest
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
from src.core.auth import AdminUser, PMUser, is_platform_user, require_tenant_user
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
# Vendor Governance Settings
# ---------------------------------------------------------------------------

VENDOR_GOVERNANCE_DEFAULTS = VendorGovernanceSettings().model_dump()


@router.get("/vendor-governance", response_model=VendorGovernanceSettings)
async def get_vendor_governance(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None),
) -> VendorGovernanceSettings:
    """Return merged vendor governance settings (defaults + custom overrides)."""
    org = current_user.organization

    if scope_org_id and is_platform_user(current_user):
        result = await session.execute(
            select(Organization).where(Organization.id == scope_org_id)
        )
        scoped_org = result.scalar_one_or_none()
        if scoped_org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        org = scoped_org

    settings = (org.settings or {}).get("vendor_governance", {})
    merged = {**VENDOR_GOVERNANCE_DEFAULTS, **settings}
    return VendorGovernanceSettings(**merged)


@router.patch("/vendor-governance", response_model=VendorGovernanceSettings)
async def update_vendor_governance(
    body: VendorGovernanceUpdateRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> VendorGovernanceSettings:
    """Update vendor governance thresholds in org settings."""
    require_tenant_user(current_user)
    org = current_user.organization

    if org.settings is None:
        org.settings = {}
    existing = org.settings.get("vendor_governance", {})

    updates = body.model_dump(exclude_none=True)
    existing.update(updates)

    # Write back — need to reassign the dict to trigger SQLAlchemy change detection
    org.settings = {**org.settings, "vendor_governance": existing}

    merged = {**VENDOR_GOVERNANCE_DEFAULTS, **existing}
    return VendorGovernanceSettings(**merged)


# ---------------------------------------------------------------------------
# Webhook Settings
# ---------------------------------------------------------------------------


@router.get("/webhooks", response_model=WebhookSettings)
async def get_webhooks(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None),
) -> WebhookSettings:
    """Return webhook configuration from org settings."""
    org = current_user.organization

    if scope_org_id and is_platform_user(current_user):
        result = await session.execute(
            select(Organization).where(Organization.id == scope_org_id)
        )
        scoped_org = result.scalar_one_or_none()
        if scoped_org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        org = scoped_org

    raw = (org.settings or {}).get("webhooks", {})
    return WebhookSettings(
        vendor_status_changed=WebhookConfig(**(raw.get("vendor_status_changed", {}))),
        sentinel_alerts=WebhookConfig(**(raw.get("sentinel_alerts", {}))),
    )


@router.patch("/webhooks", response_model=WebhookSettings)
async def update_webhooks(
    body: WebhookSettingsUpdate,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
) -> WebhookSettings:
    """Update webhook settings in org settings."""
    require_tenant_user(current_user)
    org = current_user.organization

    if org.settings is None:
        org.settings = {}
    existing = org.settings.get("webhooks", {})

    updates = body.model_dump(exclude_none=True)
    for event_name, config in updates.items():
        existing[event_name] = config

    org.settings = {**org.settings, "webhooks": existing}

    return WebhookSettings(
        vendor_status_changed=WebhookConfig(**(existing.get("vendor_status_changed", {}))),
        sentinel_alerts=WebhookConfig(**(existing.get("sentinel_alerts", {}))),
    )


@router.post("/webhooks/test")
async def test_webhook(
    body: WebhookTestRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Send a test ping to the configured webhook URL."""
    require_tenant_user(current_user)
    org = current_user.organization

    raw = (org.settings or {}).get("webhooks", {})
    config = raw.get(body.event, {})

    if not config.get("url"):
        raise HTTPException(status_code=400, detail=f"No URL configured for event '{body.event}'")

    from src.services.webhook_sender import send_webhook
    success = await send_webhook(
        url=config["url"],
        secret=config.get("secret", ""),
        event="test_ping",
        payload={
            "message": f"Test ping from Baukweli for event '{body.event}'",
            "org_name": org.name,
        },
    )

    return {"success": success, "message": "Ping sent" if success else "Ping failed — check URL and network"}


# ---------------------------------------------------------------------------
# SLA Settings
# ---------------------------------------------------------------------------

@router.get("/sla-settings")
async def get_sla_settings(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None),
):
    """Return merged SLA settings (defaults + org overrides)."""
    from src.services.sla import DEFAULT_SLA

    org = current_user.organization
    if scope_org_id and is_platform_user(current_user):
        result = await session.execute(
            select(Organization).where(Organization.id == scope_org_id)
        )
        scoped_org = result.scalar_one_or_none()
        if scoped_org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        org = scoped_org

    org_sla = (org.settings or {}).get("sla", {})
    merged = {}
    for cat, defaults in DEFAULT_SLA.items():
        merged[cat] = {**defaults, **org_sla.get(cat, {})}
    return merged


@router.patch("/sla-settings")
async def update_sla_settings(
    body: SlaSettingsUpdateRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Update per-category SLA thresholds in org settings."""
    require_tenant_user(current_user)
    org = current_user.organization

    if org.settings is None:
        org.settings = {}
    existing = org.settings.get("sla", {})

    updates = body.model_dump(exclude_none=True)
    for cat, overrides in updates.items():
        existing[cat] = {**existing.get(cat, {}), **overrides}

    org.settings = {**org.settings, "sla": existing}

    from src.services.sla import DEFAULT_SLA
    merged = {}
    for cat, defaults in DEFAULT_SLA.items():
        merged[cat] = {**defaults, **existing.get(cat, {})}
    return merged


# ---------------------------------------------------------------------------
# Digest Settings
# ---------------------------------------------------------------------------

_DIGEST_DEFAULTS = DigestSettings().model_dump()


@router.get("/digest-settings", response_model=DigestSettings)
async def get_digest_settings(
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None),
) -> DigestSettings:
    """Return digest configuration from org settings."""
    org = current_user.organization
    if scope_org_id and is_platform_user(current_user):
        result = await session.execute(
            select(Organization).where(Organization.id == scope_org_id)
        )
        scoped_org = result.scalar_one_or_none()
        if scoped_org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        org = scoped_org

    raw = (org.settings or {}).get("digest", {})
    merged = {**_DIGEST_DEFAULTS, **raw}
    return DigestSettings(**merged)


@router.patch("/digest-settings", response_model=DigestSettings)
async def update_digest_settings(
    body: DigestSettingsUpdate,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
) -> DigestSettings:
    """Update digest settings in org settings."""
    require_tenant_user(current_user)
    org = current_user.organization

    if org.settings is None:
        org.settings = {}
    existing = org.settings.get("digest", {})

    updates = body.model_dump(exclude_none=True)
    existing.update(updates)

    org.settings = {**org.settings, "digest": existing}

    merged = {**_DIGEST_DEFAULTS, **existing}
    return DigestSettings(**merged)


@router.post("/digest-preview")
async def preview_digest(
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Return a preview of the digest email HTML."""
    require_tenant_user(current_user)
    org = current_user.organization

    from src.services.digest import compute_digest_data, render_digest_html

    data = await compute_digest_data(session, org.id)
    digest_settings = (org.settings or {}).get("digest", {})
    html = render_digest_html(data, org.name, digest_settings.get("frequency", "weekly"))
    return {"html": html}


# ---------------------------------------------------------------------------
# User Sync + User List
# ---------------------------------------------------------------------------


@router.post("/sync-users", response_model=UserSyncResponse)
async def sync_users(
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Trigger an on-demand Auth0 → DB user sync for the current org."""
    require_tenant_user(current_user)

    from src.config import get_settings

    settings = get_settings()
    if not settings.auth0_domain or not settings.auth0_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auth0 credentials not configured",
        )

    from src.core.security import get_m2m_token
    from src.sync.auth0_sync import Auth0Client, Auth0Syncer

    token = await get_m2m_token()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to obtain Auth0 M2M token",
        )

    # Resolve the calling user's org so sync is scoped to it
    from src.models.organization import Organization

    org_result = await session.execute(
        select(Organization).where(Organization.id == current_user.org_id)
    )
    target_org = org_result.scalar_one_or_none()

    auth0_client = Auth0Client(domain=settings.auth0_domain, token=token)
    syncer = Auth0Syncer(client=auth0_client, session=session, target_org=target_org)
    result = await syncer.sync()
    await session.flush()

    return UserSyncResponse(
        created=result.created,
        updated=result.updated,
        deactivated=result.deactivated,
        reactivated=result.reactivated,
        skipped=result.skipped,
        errors=result.errors,
    )


@router.get("/users", response_model=OrgUsersResponse)
async def list_org_users(
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
    scope_org_id: uuid.UUID | None = Query(None, description="View another org (platform users only)"),
):
    """List users in the current (or scoped) organization."""
    from src.models.user import User

    org_id = current_user.org_id
    if scope_org_id and is_platform_user(current_user):
        org_id = scope_org_id

    result = await session.execute(
        select(User).where(User.org_id == org_id).order_by(User.email)
    )
    users = result.scalars().all()

    return OrgUsersResponse(
        users=[
            OrgUserItem(
                id=str(u.id),
                email=u.email,
                name=u.name,
                role=u.role.value,
                is_active=u.is_active,
                last_login_at=u.last_login_at.isoformat() if u.last_login_at else None,
            )
            for u in users
        ]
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
