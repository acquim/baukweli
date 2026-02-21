"""Platform admin schemas for organization management."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class OrgListItem(BaseModel):
    """Summary of an organization in the platform admin list."""
    id: uuid.UUID
    name: str
    slug: str
    domain: str | None
    tenant_status: str
    is_platform: bool
    sso_enabled: bool
    user_count: int
    building_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrgListResponse(BaseModel):
    items: list[OrgListItem]
    total: int


class OrgCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    slug: str = Field(..., min_length=1, max_length=128, pattern=r"^[a-z0-9][a-z0-9-]*$")
    domain: str | None = None


class OrgUpdateRequest(BaseModel):
    name: str | None = None
    domain: str | None = None
    tenant_status: str | None = None
