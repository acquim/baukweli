"""Role mapping Pydantic schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class RoleMappingResponse(BaseModel):
    """Response schema for a single role mapping."""

    id: uuid.UUID
    org_id: uuid.UUID
    external_group: str
    role: str
    version: int
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class RoleMappingListResponse(BaseModel):
    """Response schema for listing role mappings."""

    mappings: list[RoleMappingResponse]


class RoleMappingCreateRequest(BaseModel):
    """Request schema for creating a role mapping."""

    external_group: str = Field(..., min_length=1, max_length=256)
    role: str = Field(..., description="Baukweli role name")


class RoleMappingUpdateRequest(BaseModel):
    """Request schema for updating a role mapping (with optimistic lock)."""

    role: str = Field(..., description="New Baukweli role name")
    version: int = Field(..., description="Current version for optimistic locking")
