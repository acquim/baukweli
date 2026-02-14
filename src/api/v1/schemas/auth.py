"""Auth schemas for tenant discovery."""

from pydantic import BaseModel, EmailStr


class DiscoverRequest(BaseModel):
    """Identifier-first login: user provides email for tenant discovery."""

    email: EmailStr


class DiscoverResponse(BaseModel):
    """Tenant discovery result."""

    sso: bool
    organization_name: str | None = None
    auth0_org_id: str | None = None
