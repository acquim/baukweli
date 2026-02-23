"""Warranty certificate Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class EligibilityCheck(BaseModel):
    name: str
    passed: bool
    detail: str


class WarrantyEligibilityResponse(BaseModel):
    eligible: bool
    checks: list[EligibilityCheck]
    building_id: UUID
    building_address: str | None = None


class WarrantyCertificateResponse(BaseModel):
    id: UUID
    building_id: UUID
    building_address: str | None = None
    certificate_number: str
    status: str
    issued_at: datetime
    expires_at: datetime
    evidence_hash: str
    evidence_snapshot: dict[str, Any] | None = None


class WarrantyListResponse(BaseModel):
    certificates: list[WarrantyCertificateResponse]
    total: int


class WarrantyRevokeRequest(BaseModel):
    reason: str
