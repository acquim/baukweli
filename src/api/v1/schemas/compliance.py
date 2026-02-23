"""Compliance / auditor dashboard Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class VendorGovernanceSummary(BaseModel):
    active: int = 0
    warning: int = 0
    probation: int = 0
    blocked: int = 0


class EvidenceByCategoryItem(BaseModel):
    category: str
    total_tickets: int
    with_inspection: int
    completion_pct: float


class ComplianceOverviewResponse(BaseModel):
    evidence_completion_avg: float
    evidence_by_category: list[EvidenceByCategoryItem]
    sla_compliance_pct: float
    sla_by_category: list[dict[str, Any]]
    vendor_governance_summary: VendorGovernanceSummary
    total_buildings: int
    total_tickets: int
    total_inspections: int
    # Enhanced fields (Phase 1)
    weighted_evidence_avg: float = 0.0
    critical_gap_count: int = 0
    high_liability_gap_count: int = 0
    buildings_below_threshold: int = 0


# --- Evidence Gap Analysis ---

class EvidenceGapItem(BaseModel):
    ticket_id: UUID
    building_address: str | None = None
    category: str
    missing_items: list[str]
    weighted_score: float
    criticality: str  # "critical" | "high" | "medium" | "low"
    is_ghost: bool = False


class ComplianceGapsResponse(BaseModel):
    gaps: list[EvidenceGapItem]
    total: int
    critical_count: int
    high_count: int
    avg_weighted_score: float


# --- Action categories for audit activity ---

ACTION_CATEGORY_MAP: dict[str, str] = {
    "inspection_created": "shield_event",
    "photo_uploaded": "shield_event",
    "moisture_reading": "shield_event",
    "evidence_uploaded": "shield_event",
    "report_generated": "shield_event",
    "status_changed": "status_change",
    "ticket_status_updated": "status_change",
    "bulk_status_update": "status_change",
    "dispatch_created": "dispatch",
    "dispatch_acknowledged": "dispatch",
    "dispatch_completed": "dispatch",
    "task_created": "dispatch",
    "task_completed": "dispatch",
    "vendor_status_changed": "governance",
    "vendor_assigned": "governance",
    "appeal_filed": "governance",
    "appeal_reviewed": "governance",
    "sentinel_check": "governance",
    "ticket_viewed": "view",
    "viewed": "view",
}


def classify_action(action: str) -> str | None:
    """Classify an audit log action into a category."""
    return ACTION_CATEGORY_MAP.get(action)


class AuditActivityEntry(BaseModel):
    id: UUID
    ticket_id: UUID
    ticket_description: str | None = None
    building_address: str | None = None
    user_email: str | None = None
    action: str
    action_category: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime


class AuditActivityResponse(BaseModel):
    entries: list[AuditActivityEntry]
    total: int
    page: int
    page_size: int
