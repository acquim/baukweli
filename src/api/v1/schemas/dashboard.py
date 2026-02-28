"""Dashboard-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


# --- Summary ---

class StatusBreakdown(BaseModel):
    detected: int = 0
    assigned: int = 0
    inspected: int = 0
    work_done: int = 0
    verified: int = 0
    resolved: int = 0


class CategoryBreakdown(BaseModel):
    category: str
    count: int
    ghost_count: int = 0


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
    last_inspection_date: datetime | None = None


class DashboardMapResponse(BaseModel):
    buildings: list[MapBuilding]


# --- Risk Trend ---

class RiskTrendPoint(BaseModel):
    month: str
    new_tickets: int
    ghost_tickets: int
    avg_risk: float


class RiskTrendResponse(BaseModel):
    trend: list[RiskTrendPoint]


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


class VendorCategoryBenchmark(BaseModel):
    category: str
    vendor_ghost_rate_pct: float
    category_avg_ghost_rate_pct: float
    vendor_ticket_count: int
    vendor_ghost_count: int


class VendorAccountability(BaseModel):
    vendor_id: UUID
    vendor_name: str
    total_tickets: int
    ghost_count: int
    ghost_rate_pct: float
    estimated_ghost_cost: float | None = None
    ghost_rate_trend: str | None = None  # "improving", "worsening", "stable", or null
    reliability_index: float | None = None  # 0-100
    vendor_health_badge: str | None = None  # "CRITICAL", "WARNING", "HEALTHY"
    vendor_status: str = "active"
    blocked_categories: list[str] | None = None
    categories: list[VendorCategoryBreakdown]
    category_benchmarks: list[VendorCategoryBenchmark] | None = None


class VendorAccountabilityResponse(BaseModel):
    vendors: list[VendorAccountability]
    portfolio_avg_ghost_rate: float = 0.0


# --- Vendor Deep-Dive ---

class VendorGhostUnit(BaseModel):
    unit_id: str
    floor: int
    position: int
    ghost_count: int
    total_count: int
    categories: list[str]


class VendorGhostBuilding(BaseModel):
    building_id: UUID
    building_address: str
    floor_count: int
    units_per_floor: int
    ghost_units: list[VendorGhostUnit]
    total_ghosts: int
    riser_concentration: bool = False  # True if >60% of ghosts in single riser


class AlternativeVendor(BaseModel):
    vendor_id: UUID
    vendor_name: str
    ghost_rate_pct: float
    shared_categories: list[str]
    total_tickets_in_categories: int
    estimated_annual_savings: float | None = None
    shared_building_count: int = 0


class VendorDeepDiveResponse(BaseModel):
    vendor_id: UUID
    vendor_name: str
    total_tickets: int
    ghost_count: int
    ghost_rate_pct: float
    estimated_ghost_cost: float | None
    avg_recurrence_gap_days: float | None
    reliability_index: float | None = None
    vendor_health_badge: str | None = None
    vendor_status: str = "active"
    blocked_categories: list[str] | None = None
    status_reason: str | None = None
    status_changed_at: datetime | None = None
    status_changed_by_email: str | None = None
    categories: list[VendorCategoryBreakdown]
    category_benchmarks: list[VendorCategoryBenchmark] | None = None
    category_strengths: list[VendorCategoryBreakdown]
    ghost_buildings: list[VendorGhostBuilding] | None = None
    alternative_vendors: list[AlternativeVendor]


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
    vendor_status: str = "active"
    blocked_categories: list[str] | None = None
    created_at: datetime
    updated_at: datetime


class VendorListResponse(BaseModel):
    vendors: list[VendorResponse]


# --- Vendor Status / Governance ---

class VendorStatusUpdateRequest(BaseModel):
    status: str  # "active", "probation", "blocked"
    reason: str | None = None
    blocked_categories: list[str] | None = None  # Required when status="blocked"


class VendorStatusResponse(BaseModel):
    vendor_id: UUID
    vendor_name: str
    vendor_status: str
    blocked_categories: list[str] | None
    status_reason: str | None
    status_changed_at: datetime | None
    status_changed_by_email: str | None


# --- Sentinel ---

class SentinelAlert(BaseModel):
    vendor_id: UUID
    vendor_name: str
    current_status: str
    recommended_action: str  # "warning", "probation", "block"
    ghost_rate_pct: float
    threshold_breached: float
    categories_at_risk: list[str]
    total_tickets: int
    is_high_liability: bool


class SentinelResponse(BaseModel):
    alerts: list[SentinelAlert]
    thresholds: dict  # current governance thresholds for context


# --- Ticket Evidence Detail ---

class InspectionEvidence(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    inspector_id: UUID | None
    metadata: dict[str, Any] | None = Field(default=None, alias="metadata_")
    photo_urls: list[str] | None
    notes: str | None
    latitude: float | None = None
    longitude: float | None = None
    geotag_accuracy: float | None = None
    created_at: datetime


class GhostTimelineEntry(BaseModel):
    ticket_id: UUID
    description: str
    category: str
    status: str
    ticket_created_at: datetime
    vendor_name: str | None
    has_inspection: bool
    inspection_notes: str | None
    inspection_date: datetime | None
    nlp_keywords: list[str]
    source_type: str = "erp_import"  # "erp_import" | "caretaker_log" | "tenant_report"
    gap_days_from_previous: int | None = None
    erp_source_name: str | None = None
    photo_urls: list[str] = []
    photo_count: int = 0


class VendorInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    contact_email: str | None
    phone: str | None
    specializations: list[str] | None
    vendor_status: str = "active"
    blocked_categories: list[str] | None = None


class EvidenceReadiness(BaseModel):
    has_inspection: bool
    has_moisture_reading: bool
    has_photos: bool
    has_tenant_statement: bool
    completion_pct: float
    level: str  # "green", "yellow", "red"


class AuditLogEntry(BaseModel):
    id: UUID
    action: str
    user_email: str
    details: dict[str, Any] | None = None
    created_at: datetime


class AuditLogResponse(BaseModel):
    entries: list[AuditLogEntry]


class TicketEvidenceResponse(BaseModel):
    ticket_id: UUID
    description: str
    category: str
    status: str
    is_ghost: bool
    human_flagged: bool
    unit_id: str | None
    ticket_created_at: datetime
    building_id: UUID
    building_erp_id: str
    building_address: str
    floor_count: int
    units_per_floor: int
    building_latitude: float | None = None
    building_longitude: float | None = None
    risk_score: float = 0.0
    ghost_chain_length: int = 0
    inspections: list[InspectionEvidence]
    ghost_timeline: list[GhostTimelineEntry]
    evidence_readiness: EvidenceReadiness
    vendor: VendorInfo | None
    sla_response_deadline: datetime | None = None
    sla_resolution_deadline: datetime | None = None
    sla_status: str | None = None  # "on_track", "at_risk", "breached"


# --- Vendor Appeals ---


class VendorAppealCreateRequest(BaseModel):
    reason: str


class VendorAppealReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: str | None = None


class VendorAppealResponse(BaseModel):
    id: UUID
    vendor_id: UUID
    appeal_reason: str
    status: str
    reviewer_email: str | None = None
    reviewer_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
    estimated_leakage: float | None = None
    leakage_details: dict | None = None


class VendorAppealListResponse(BaseModel):
    appeals: list[VendorAppealResponse]


# --- Delta View (Verification) ---


class DeltaPhase(BaseModel):
    moisture_readings: dict[str, Any] | None = None
    photo_urls: list[str] = []
    inspector_id: UUID | None = None
    inspector_name: str | None = None
    created_at: datetime | None = None


class DeltaResult(BaseModel):
    moisture_change_pct: float | None = None
    verdict: str  # "success", "critical", "improved", "no_data"
    meets_threshold: bool


class DeltaViewResponse(BaseModel):
    ticket_id: UUID
    category: str
    pre_fix: DeltaPhase
    post_fix: DeltaPhase
    delta: DeltaResult


# ---------------------------------------------------------------------------
# Risk Command Center
# ---------------------------------------------------------------------------

LIABILITY_VECTORS: dict[str, set[str]] = {
    "legal_health":  {"LEGAL_MOLD"},
    "structural":    {"STRUCTURAL_ROOF", "STRUCTURAL_FACADE"},
    "life_safety":   {"SAFETY_FIRE", "MEP_ELECTRIC"},
    "habitability":  {"MEP_PLUMBING", "MEP_HEATING", "MEP_ELEVATOR"},
}

VECTOR_LABELS: dict[str, str] = {
    "legal_health": "Legal / Health",
    "structural":   "Structural Integrity",
    "life_safety":  "Life Safety",
    "habitability": "Habitability",
}

LIABILITY_THREATS: dict[str, str] = {
    "LEGAL_MOLD":        "BGB §536 — Rent Reduction / Health Hazard",
    "SAFETY_FIRE":       "Brandschutzverordnung — Life Safety",
    "MEP_ELECTRIC":      "VDE 0100 — Electrical Safety",
    "STRUCTURAL_ROOF":   "DIN 18531 — Structural Integrity",
    "STRUCTURAL_FACADE": "Fassadensicherung — Falling Debris",
    "MEP_PLUMBING":      "Wasserschaden — Water Damage Liability",
    "MEP_HEATING":       "HeizKV — Heating Supply Obligation",
    "MEP_ELEVATOR":      "BetrSichV — Elevator Safety",
}

# Reverse lookup: category → vector key
_CATEGORY_TO_VECTOR: dict[str, str] = {}
for _vec, _cats in LIABILITY_VECTORS.items():
    for _cat in _cats:
        _CATEGORY_TO_VECTOR[_cat] = _vec


class RiskCommandCase(BaseModel):
    ticket_id: UUID
    building_id: UUID
    building_address: str
    unit_id: str | None
    description: str
    category: str
    liability_vector: str
    liability_threat: str
    status: str
    is_ghost: bool
    human_flagged: bool
    evidence_status: dict[str, bool]
    evidence_completion_pct: float
    criticality: str
    missing_items: list[str]
    riser_id: str | None
    ghost_chain_length: int
    vendor_name: str | None
    ticket_created_at: datetime


class VectorSummary(BaseModel):
    vector: str
    label: str
    total_cases: int
    critical_count: int
    avg_completion: float
    categories: list[str]


class RiskCommandResponse(BaseModel):
    total_cases: int
    avg_evidence_completion: float
    global_shield_score: float
    critical_gap_count: int
    vectors: list[VectorSummary]
    cases: list[RiskCommandCase]
    total_pages: int
    page: int
    page_size: int


class RiskHeatmapUnit(BaseModel):
    unit_id: str
    floor: int
    position: int
    risk_level: str
    ticket_count: int
    open_ticket_count: int
    has_ghost: bool
    categories: list[str]
    liability_stack_score: float
    category_breakdown: list[dict]


class RiserSummary(BaseModel):
    riser_id: str
    position: int
    avg_risk_score: float
    total_open_tickets: int
    ghost_rate: float
    has_causal_chain: bool
    categories: list[str]


class RiskHeatmapResponse(BaseModel):
    building_id: UUID
    address: str
    floor_count: int
    units_per_floor: int
    units: list[RiskHeatmapUnit]
    risers: list[RiserSummary]


# ---------------------------------------------------------------------------
# Data Health Score
# ---------------------------------------------------------------------------


class BuildingHealthItem(BaseModel):
    building_id: str
    building_address: str
    erp_id: str
    overall_score: float
    shield_level: str  # "active" | "pending" | "inactive"
    metadata_score: float
    master_data_score: float
    evidence_score: float
    operational_score: float
    action_items: list[str]
    unit_count: int
    units_with_master_data: int


class DataHealthResponse(BaseModel):
    portfolio_score: float
    portfolio_level: str
    buildings: list[BuildingHealthItem]
    total_buildings: int
    active_count: int
    pending_count: int
    inactive_count: int


# ---------------------------------------------------------------------------
# Onboarding Status
# ---------------------------------------------------------------------------


class OnboardingStatusResponse(BaseModel):
    has_buildings: bool
    has_master_data: bool
    has_inspections: bool
    building_count: int
    unit_count: int
    tenant_count: int
    data_health_score: float
