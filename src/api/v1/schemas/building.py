"""Building-related Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AssignedCaretakerInfo(BaseModel):
    """Minimal caretaker user info for building assignment display."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class BuildingResponse(BaseModel):
    """Building response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    erp_id: str
    address: str
    risk_score: float
    latitude: float | None = None
    longitude: float | None = None
    floor_count: int
    units_per_floor: int
    assigned_caretakers: list[AssignedCaretakerInfo] = []
    created_at: datetime
    updated_at: datetime


class BuildingWithTicketsResponse(BuildingResponse):
    """Building response with associated tickets."""

    ticket_count: int = 0
    ghost_ticket_count: int = 0


class BuildingListResponse(BaseModel):
    """Paginated list of buildings."""

    items: list[BuildingResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class UnitRiskData(BaseModel):
    """Risk data for a single unit."""

    unit_id: str
    floor: int
    position: int
    ticket_count: int
    open_ticket_count: int
    inspected_count: int = 0
    max_priority: int
    risk_level: str  # "low", "medium", "high", "critical"
    has_ghost: bool
    categories: list[str]


class BuildingHeatmapResponse(BaseModel):
    """Heatmap data for a building."""

    building_id: UUID
    erp_id: str
    address: str
    floor_count: int
    units_per_floor: int
    units: list[UnitRiskData]
    total_tickets: int
    total_open_tickets: int
