"""Ingestion-related Pydantic schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class CSVIngestResponse(BaseModel):
    """Response from CSV ingestion endpoint."""

    success: bool
    total_rows: int
    valid_rows: int
    new_tickets: int
    duplicate_tickets: int
    ghost_tickets: int
    new_buildings: int
    new_vendors: int = 0
    erp_system: str
    errors: list[str] = Field(default_factory=list)


class APIIngestRequest(BaseModel):
    """Request for single ticket ingestion via API."""

    building_id: str = Field(..., description="ERP building identifier")
    description: str = Field(..., min_length=1, description="Ticket description")
    category: str | None = Field(None, description="Raw category from source")
    unit_id: str | None = Field(None, description="Unit identifier within building")
    created_at: datetime | None = Field(None, description="Ticket creation time")
    address: str | None = Field(None, description="Building address (for new buildings)")


class APIIngestResponse(BaseModel):
    """Response from single ticket ingestion."""

    success: bool
    ticket_id: str
    is_duplicate: bool
    is_ghost: bool
    category_normalized: str
    message: str


class XMLIngestResponse(BaseModel):
    """Response from XML ingestion endpoint."""

    success: bool
    total_records: int
    valid_records: int
    new_tickets: int
    duplicate_tickets: int
    ghost_tickets: int
    new_buildings: int
    new_vendors: int = 0
    erp_system: str
    parse_errors: list[str] = Field(default_factory=list)
    pipeline_errors: list[str] = Field(default_factory=list)
