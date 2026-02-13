"""Dashboard-related Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# --- Summary ---

class StatusBreakdown(BaseModel):
    detected: int = 0
    assigned: int = 0
    inspected: int = 0
    resolved: int = 0


class CategoryBreakdown(BaseModel):
    category: str
    count: int


class DashboardSummaryResponse(BaseModel):
    total_buildings: int
    total_tickets: int
    open_tickets: int
    ghost_tickets: int
    tickets_by_status: StatusBreakdown
    tickets_by_category: list[CategoryBreakdown]
    avg_risk_score: float
    high_risk_building_count: int


# --- Map ---

class MapBuilding(BaseModel):
    id: UUID
    erp_id: str
    address: str
    latitude: float | None
    longitude: float | None
    risk_score: float
    open_ticket_count: int
    ghost_ticket_count: int
    top_category: str | None


class DashboardMapResponse(BaseModel):
    buildings: list[MapBuilding]


# --- Liability Shield ---

class LiabilityCase(BaseModel):
    ticket_id: UUID
    building_id: UUID
    building_address: str
    unit_id: str | None
    description: str
    status: str
    is_ghost: bool
    human_flagged: bool
    has_inspection: bool
    has_moisture_reading: bool
    has_photos: bool
    evidence_completion_pct: float
    ticket_created_at: datetime


class LiabilityShieldResponse(BaseModel):
    total_cases: int
    avg_evidence_completion: float
    cases: list[LiabilityCase]


# --- Vendor Accountability ---

class VendorCategoryBreakdown(BaseModel):
    category: str
    count: int


class VendorAccountability(BaseModel):
    vendor_id: UUID
    vendor_name: str
    total_tickets: int
    ghost_count: int
    ghost_rate_pct: float
    categories: list[VendorCategoryBreakdown]


class VendorAccountabilityResponse(BaseModel):
    vendors: list[VendorAccountability]


# --- Vendor CRUD ---

class VendorCreateRequest(BaseModel):
    name: str
    contact_email: str | None = None
    phone: str | None = None
    specializations: list[str] | None = None


class VendorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    contact_email: str | None
    phone: str | None
    specializations: list[str] | None
    created_at: datetime
    updated_at: datetime


class VendorListResponse(BaseModel):
    vendors: list[VendorResponse]
