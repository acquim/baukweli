"""Organization schemas for admin settings."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class OrganizationResponse(BaseModel):
    """Organization details visible to admins."""

    id: UUID
    name: str
    slug: str
    domain: str | None
    auth0_org_id: str | None
    sso_enabled: bool
    tenant_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrganizationUpdateRequest(BaseModel):
    """Partial update for organization settings."""

    name: str | None = None
    domain: str | None = None
