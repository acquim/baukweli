"""Ticket CRUD endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.ticket import (
    TicketDetailResponse,
    TicketListResponse,
    TicketResponse,
    TicketStatusEnum,
)
from src.core.auth import CaretakerUser, CurrentUser
from src.core.dependencies import DbSession
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.user import User
from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=TicketListResponse)
async def list_tickets(
    session: DbSession,
    current_user: CurrentUser,
    building_id: UUID | None = Query(None, description="Filter by building ID"),
    category: str | None = Query(None, description="Filter by normalized category"),
    is_ghost: bool | None = Query(None, description="Filter ghost tickets"),
    status: TicketStatusEnum | None = Query(None, description="Filter by status"),
    unit_id: str | None = Query(None, description="Filter by unit ID (use 'unassigned' for tickets with no unit)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
) -> TicketListResponse:
    """
    List tickets with optional filters.

    Supports pagination and filtering by building, category, ghost status, etc.
    """
    # Build query scoped to org
    query = select(Ticket).where(Ticket.org_id == current_user.org_id)

    if building_id:
        query = query.where(Ticket.building_id == building_id)
    if category:
        query = query.where(Ticket.category == category)
    if is_ghost is not None:
        query = query.where(Ticket.is_ghost == is_ghost)
    if status:
        query = query.where(Ticket.status == TicketStatus(status.value))
    if unit_id:
        if unit_id == "unassigned":
            query = query.where(Ticket.unit_id.is_(None))
        else:
            query = query.where(Ticket.unit_id == unit_id)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Ticket.ticket_created_at.desc()).offset(offset).limit(page_size)

    # Execute query
    result = await session.execute(query)
    tickets = result.scalars().all()

    # Calculate total pages
    total_pages = (total + page_size - 1) // page_size

    return TicketListResponse(
        items=[TicketResponse.model_validate(t) for t in tickets],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
async def get_ticket(
    session: DbSession,
    current_user: CurrentUser,
    ticket_id: UUID,
) -> TicketDetailResponse:
    """Get a single ticket by ID with building details."""
    query = (
        select(Ticket)
        .options(selectinload(Ticket.building))
        .where(Ticket.id == ticket_id, Ticket.org_id == current_user.org_id)
    )

    result = await session.execute(query)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    response = TicketDetailResponse.model_validate(ticket)
    if ticket.building:
        response.building_erp_id = ticket.building.erp_id
        response.building_address = ticket.building.address

    # Resolve last inspection info for stale state detection
    last_inspection_query = (
        select(Inspection)
        .where(Inspection.ticket_id == ticket_id)
        .order_by(Inspection.created_at.desc())
        .limit(1)
    )
    insp_result = await session.execute(last_inspection_query)
    last_inspection = insp_result.scalar_one_or_none()

    if last_inspection:
        response.last_inspected_at = last_inspection.created_at
        if last_inspection.inspector_id:
            user_result = await session.execute(
                select(User).where(User.id == last_inspection.inspector_id)
            )
            user = user_result.scalar_one_or_none()
            if user:
                response.last_inspected_by = user.name or user.email

    return response


@router.get("/building/{building_id}", response_model=TicketListResponse)
async def get_tickets_by_building(
    session: DbSession,
    current_user: CurrentUser,
    building_id: UUID,
    is_ghost: bool | None = Query(None, description="Filter ghost tickets"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> TicketListResponse:
    """Get all tickets for a specific building."""
    # Verify building exists and belongs to org
    building_query = select(Building).where(
        Building.id == building_id, Building.org_id == current_user.org_id
    )
    building_result = await session.execute(building_query)
    building = building_result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Build ticket query
    query = select(Ticket).where(
        Ticket.building_id == building_id, Ticket.org_id == current_user.org_id
    )

    if is_ghost is not None:
        query = query.where(Ticket.is_ghost == is_ghost)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination and ordering
    offset = (page - 1) * page_size
    query = query.order_by(Ticket.ticket_created_at.desc()).offset(offset).limit(page_size)

    result = await session.execute(query)
    tickets = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return TicketListResponse(
        items=[TicketResponse.model_validate(t) for t in tickets],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/{ticket_id}/status")
async def update_ticket_status(
    session: DbSession,
    current_user: CaretakerUser,
    ticket_id: UUID,
    status: TicketStatusEnum,
) -> TicketResponse:
    """Update a ticket's status."""
    query = select(Ticket).where(
        Ticket.id == ticket_id, Ticket.org_id == current_user.org_id
    )
    result = await session.execute(query)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    ticket.status = TicketStatus(status.value)

    # Resolve ghost cluster when status moves to INSPECTED or RESOLVED
    if ticket.is_ghost and status.value in ("inspected", "resolved"):
        await resolve_ghost_cluster_if_complete(session, ticket, current_user.org_id)

    await session.commit()
    await session.refresh(ticket)

    return TicketResponse.model_validate(ticket)
