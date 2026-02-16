"""Field mapping Pydantic schemas."""

from pydantic import BaseModel, Field


class FuzzyMatchItem(BaseModel):
    """A single fuzzy match suggestion."""

    source_column: str
    canonical_field: str
    confidence: int
    matched_reference: str


class AnalyzeResponse(BaseModel):
    """Response from CSV column analysis."""

    erp_system: str
    headers: list[str]
    auto_mapped: list[FuzzyMatchItem]
    needs_confirmation: list[FuzzyMatchItem]
    unmatched: list[str]


class MappingEntry(BaseModel):
    """A single confirmed mapping."""

    source_column: str = Field(..., description="Original column name")
    canonical_field: str = Field(..., description="Canonical field name")


class ConfirmMappingRequest(BaseModel):
    """Request to save confirmed column mappings."""

    erp_system_hint: str | None = Field(None, description="Optional ERP system label")
    mappings: list[MappingEntry] = Field(..., min_length=1)


class CustomMappingResponse(BaseModel):
    """A stored custom column mapping."""

    id: str
    org_id: str
    erp_system_hint: str | None
    source_column: str
    canonical_field: str
    confidence: int
    confirmed_by: str | None
    created_at: str
