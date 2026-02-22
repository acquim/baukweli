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


class AuditActivityEntry(BaseModel):
    id: UUID
    ticket_id: UUID
    ticket_description: str | None = None
    building_address: str | None = None
    user_email: str | None = None
    action: str
    details: dict[str, Any] | None = None
    created_at: datetime


class AuditActivityResponse(BaseModel):
    entries: list[AuditActivityEntry]
    total: int
    page: int
    page_size: int
