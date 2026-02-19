"""Morning briefing Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PriorityTicket(BaseModel):
    """A prioritized ticket for the morning briefing."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    building_id: UUID
    description_clean: str
    category: str
    unit_id: str | None
    is_ghost: bool
    human_flagged: bool
    ticket_created_at: datetime
    priority_score: float
    severity_score: float
    recurrence_score: float
    human_flag_score: float


class BriefingResponse(BaseModel):
    """Morning briefing response for a building."""

    building_id: UUID
    building_erp_id: str
    building_address: str
    priorities: list[PriorityTicket]
    completed_today: list[PriorityTicket] = []
    total_open_tickets: int
    ghost_count: int
    human_flagged_count: int
    generated_at: datetime
    inspector_completed_today: int = 0


class NextPriorityResponse(BaseModel):
    """Response for next-priority endpoint."""

    ticket: PriorityTicket | None = None
