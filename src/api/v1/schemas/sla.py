"""SLA tracking Pydantic schemas."""

from pydantic import BaseModel


class SlaCategoryStats(BaseModel):
    category: str
    total: int
    on_track: int
    at_risk: int
    breached: int


class SlaOverviewResponse(BaseModel):
    compliance_pct: float
    total_tracked: int
    on_track_count: int
    at_risk_count: int
    breached_count: int
    by_category: list[SlaCategoryStats]


class SlaSettingsUpdateRequest(BaseModel):
    """Partial SLA settings update — keys are category names."""
    LEGAL_MOLD: dict[str, int] | None = None
    SAFETY_FIRE: dict[str, int] | None = None
    MEP_ELECTRIC: dict[str, int] | None = None
    MEP_PLUMBING: dict[str, int] | None = None
    MEP_HEATING: dict[str, int] | None = None
    default: dict[str, int] | None = None
