"""Morning briefing endpoints with priority calculation."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from src.api.v1.schemas.briefing import BriefingResponse, PriorityTicket
from src.core.auth import CurrentUser, PMUser
from src.core.dependencies import DbSession
from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.services.nlp.taxonomy import CATEGORY_PRIORITY, MaintenanceCategory

router = APIRouter(prefix="/briefing", tags=["briefing"])


# Priority weights from the plan
SEVERITY_WEIGHT = 0.5
RECURRENCE_WEIGHT = 0.3
HUMAN_FLAG_WEIGHT = 0.2


def calculate_priority_score(
    category: str,
    is_ghost: bool,
    human_flagged: bool,
) -> tuple[float, float, float, float]:
    """
    Calculate priority score for a ticket.

    Returns:
        Tuple of (total_score, severity_score, recurrence_score, human_flag_score)
    """
    # Severity from category priority (normalized to 0-100)
    try:
        cat = MaintenanceCategory(category)
        severity = float(CATEGORY_PRIORITY.get(cat, 0))
    except ValueError:
        severity = 0.0

    # Recurrence score (ghost = 100, not ghost = 0)
    recurrence = 100.0 if is_ghost else 0.0

    # Human flag score (flagged = 100, not flagged = 0)
    human_flag = 100.0 if human_flagged else 0.0

    # Weighted total
    total = (
        severity * SEVERITY_WEIGHT
        + recurrence * RECURRENCE_WEIGHT
        + human_flag * HUMAN_FLAG_WEIGHT
    )

    return total, severity, recurrence, human_flag


@router.get("/{building_id}/priorities", response_model=BriefingResponse)
async def get_building_priorities(
    session: DbSession,
    current_user: CurrentUser,
    building_id: UUID,
    limit: int = Query(3, ge=1, le=20, description="Number of top priorities to return"),
) -> BriefingResponse:
    """
    Get morning briefing priorities for a building.

    Returns the top N tickets sorted by priority score,
    calculated using the formula:
    Score = (Severity x 0.5) + (Recurrence x 0.3) + (Human Flag x 0.2)
    """
    # Get building scoped to org
    building_query = select(Building).where(
        Building.id == building_id, Building.org_id == current_user.org_id
    )
    building_result = await session.execute(building_query)
    building = building_result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Get open tickets for this building (not resolved, scoped to org)
    tickets_query = (
        select(Ticket)
        .where(Ticket.building_id == building_id)
        .where(Ticket.org_id == current_user.org_id)
        .where(Ticket.status != TicketStatus.RESOLVED)
    )
    tickets_result = await session.execute(tickets_query)
    tickets = tickets_result.scalars().all()

    # Calculate priorities for each ticket
    priority_tickets = []
    ghost_count = 0
    human_flagged_count = 0

    for ticket in tickets:
        if ticket.is_ghost:
            ghost_count += 1
        if ticket.human_flagged:
            human_flagged_count += 1

        total, severity, recurrence, human_flag = calculate_priority_score(
            ticket.category,
            ticket.is_ghost,
            ticket.human_flagged,
        )

        priority_tickets.append(
            PriorityTicket(
                id=ticket.id,
                building_id=ticket.building_id,
                description_clean=ticket.description_clean,
                category=ticket.category,
                unit_id=ticket.unit_id,
                is_ghost=ticket.is_ghost,
                human_flagged=ticket.human_flagged,
                ticket_created_at=ticket.ticket_created_at,
                priority_score=total,
                severity_score=severity,
                recurrence_score=recurrence,
                human_flag_score=human_flag,
            )
        )

    # Sort by priority score (descending) and take top N
    priority_tickets.sort(key=lambda t: t.priority_score, reverse=True)
    top_priorities = priority_tickets[:limit]

    return BriefingResponse(
        building_id=building.id,
        building_erp_id=building.erp_id,
        building_address=building.address,
        priorities=top_priorities,
        total_open_tickets=len(tickets),
        ghost_count=ghost_count,
        human_flagged_count=human_flagged_count,
        generated_at=datetime.utcnow(),
    )


@router.patch("/{building_id}/tickets/{ticket_id}/flag")
async def toggle_human_flag(
    session: DbSession,
    current_user: PMUser,
    building_id: UUID,
    ticket_id: UUID,
    flagged: bool = Query(..., description="Set human flag value"),
) -> dict:
    """Toggle the human_flagged status on a ticket."""
    # Verify building exists and belongs to org
    building_query = select(Building).where(
        Building.id == building_id, Building.org_id == current_user.org_id
    )
    building_result = await session.execute(building_query)
    building = building_result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Get ticket (scoped to org)
    ticket_query = (
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .where(Ticket.building_id == building_id)
        .where(Ticket.org_id == current_user.org_id)
    )
    ticket_result = await session.execute(ticket_query)
    ticket = ticket_result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    ticket.human_flagged = flagged
    await session.commit()

    return {
        "ticket_id": str(ticket_id),
        "human_flagged": flagged,
        "message": f"Ticket {'flagged' if flagged else 'unflagged'} successfully",
    }
