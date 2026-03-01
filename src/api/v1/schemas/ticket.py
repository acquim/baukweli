"""Ticket-related Pydantic schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator


class TicketStatusEnum(str, Enum):
    """Ticket status enum for API."""

    DETECTED = "detected"
    ASSIGNED = "assigned"
    INSPECTED = "inspected"
    WORK_DONE = "work_done"
    VERIFIED = "verified"
    RESOLVED = "resolved"


class TicketResponse(BaseModel):
    """Ticket response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    building_id: UUID
    description_clean: str
    category_raw: str | None
    category: str
    is_ghost: bool
    ghost_related_ids: list | None
    unit_id: str | None

    @field_validator("ghost_related_ids", mode="before")
    @classmethod
    def _normalise_ghost_ids(cls, v: object) -> list | None:
        if v is None:
            return None
        if isinstance(v, dict):
            return v.get("related", [])
        return v
    status: TicketStatusEnum
    human_flagged: bool
    vendor_id: UUID | None = None
    source_id: str | None = None
    source_system: str | None = None
    ticket_created_at: datetime
    created_at: datetime
    updated_at: datetime


class TicketDetailResponse(TicketResponse):
    """Detailed ticket response with building info."""

    building_erp_id: str | None = None
    building_address: str | None = None
    last_inspected_by: str | None = None
    last_inspected_at: datetime | None = None


class TicketListResponse(BaseModel):
    """Paginated list of tickets."""

    items: list[TicketResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TicketQueryParams(BaseModel):
    """Query parameters for ticket listing."""

    building_id: UUID | None = None
    category: str | None = None
    is_ghost: bool | None = None
    status: TicketStatusEnum | None = None
    unit_id: str | None = None
    page: int = 1
    page_size: int = 50


# --- Vendor Assignment ---


class TicketVendorUpdateRequest(BaseModel):
    vendor_id: UUID | None = None


class TicketVendorUpdateResponse(BaseModel):
    ticket_id: UUID
    vendor_id: UUID | None
    vendor_name: str | None
    warning: str | None = None
