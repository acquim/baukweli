"""Bulk operations Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from src.api.v1.schemas.ticket import TicketStatusEnum


class BulkStatusUpdateRequest(BaseModel):
    ticket_ids: list[UUID] = Field(..., min_length=1, max_length=100)
    status: TicketStatusEnum


class BulkStatusUpdateResponse(BaseModel):
    updated_count: int
    errors: list[str]


class BulkVendorUpdateRequest(BaseModel):
    ticket_ids: list[UUID] = Field(..., min_length=1, max_length=100)
    vendor_id: UUID | None


class BulkVendorUpdateResponse(BaseModel):
    updated_count: int
    errors: list[str]
    warnings: list[str]
