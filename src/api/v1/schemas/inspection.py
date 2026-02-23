"""Inspection-related Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InspectionCreateRequest(BaseModel):
    """Request schema for creating an inspection."""

    ticket_id: UUID
    inspector_id: UUID | None = None
    metadata_: dict = Field(default_factory=dict, alias="metadata")
    notes: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    geotag_accuracy: float | None = None
    inspection_type: str = "baseline"

    model_config = ConfigDict(populate_by_name=True)


class InspectionResponse(BaseModel):
    """Inspection response schema."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    ticket_id: UUID
    inspector_id: UUID | None
    metadata_: dict | None = Field(None, serialization_alias="metadata")
    photo_urls: list[str] | None
    notes: str | None
    latitude: float | None = None
    longitude: float | None = None
    geotag_accuracy: float | None = None
    inspection_type: str = "baseline"
    created_at: datetime
    updated_at: datetime


class InspectionDetailResponse(InspectionResponse):
    """Detailed inspection response with ticket info."""

    ticket_category: str | None = None
    ticket_unit_id: str | None = None
    building_id: UUID | None = None
    building_address: str | None = None
    inspector_name: str | None = None


class InspectionListResponse(BaseModel):
    """Paginated list of inspections."""

    items: list[InspectionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class InspectionUploadResponse(BaseModel):
    """Response for inspection creation with file upload."""

    inspection: InspectionResponse
    uploaded_photos: int
    message: str
