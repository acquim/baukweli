"""Auth schemas for tenant discovery and user profile."""

from uuid import UUID

from pydantic import BaseModel, EmailStr


class DiscoverRequest(BaseModel):
    """Identifier-first login: user provides email for tenant discovery."""

    email: EmailStr


class DiscoverResponse(BaseModel):
    """Tenant discovery result."""

    sso: bool
    organization_name: str | None = None
    auth0_org_id: str | None = None


class MeResponse(BaseModel):
    """Current user profile returned by /auth/me."""

    user_id: UUID
    email: str
    name: str | None
    role: str
    org_id: UUID
    org_name: str
    inspector_id: UUID | None = None
    tenant_status: str
    is_platform_user: bool = False
