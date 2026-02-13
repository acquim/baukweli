"""Building-related Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class BuildingResponse(BaseModel):
    """Building response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    erp_id: str
    address: str
    risk_score: float
    created_at: datetime
    updated_at: datetime


class BuildingWithTicketsResponse(BuildingResponse):
    """Building response with associated tickets."""

    ticket_count: int = 0
    ghost_ticket_count: int = 0
