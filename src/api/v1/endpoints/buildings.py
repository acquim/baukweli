"""Building CRUD and heatmap endpoints."""

from collections import defaultdict
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from src.api.v1.schemas.building import (
    BuildingHeatmapResponse,
    BuildingListResponse,
    BuildingResponse,
    UnitRiskData,
)
from src.core.auth import CurrentUser
from src.core.dependencies import DbSession
from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus
from src.services.nlp.taxonomy import CATEGORY_PRIORITY, MaintenanceCategory

router = APIRouter(prefix="/buildings", tags=["buildings"])


def get_risk_level(max_priority: int, ticket_count: int, has_ghost: bool) -> str:
    """Calculate risk level based on priority, count, and ghost status."""
    if max_priority >= 90 or (has_ghost and ticket_count >= 3):
        return "critical"
    elif max_priority >= 70 or (has_ghost and ticket_count >= 2):
        return "high"
    elif max_priority >= 40 or ticket_count >= 2:
        return "medium"
    return "low"


def parse_unit_position(unit_id: str, floor_count: int, units_per_floor: int) -> tuple[int, int]:
    """
    Parse unit_id to extract floor and position.

    Supports formats like:
    - "101" -> floor 1, position 1
    - "EG-02" -> floor 0 (ground), position 2
    - "2.3" -> floor 2, position 3
    - "B1-01" -> basement floor -1, position 1
    """
    if not unit_id:
        return 0, 0

    unit_clean = unit_id.upper().strip()

    # Handle basement (B1, B2, etc.)
    if unit_clean.startswith("B"):
        try:
            parts = unit_clean[1:].split("-")
            basement_level = int(parts[0])
            position = int(parts[1]) if len(parts) > 1 else 1
            return -basement_level, position
        except (ValueError, IndexError):
            pass

    # Handle ground floor (EG)
    if unit_clean.startswith("EG"):
        try:
            parts = unit_clean.split("-")
            position = int(parts[1]) if len(parts) > 1 else 1
            return 0, position
        except (ValueError, IndexError):
            pass

    # Handle dot notation (2.3)
    if "." in unit_clean:
        try:
            parts = unit_clean.split(".")
            return int(parts[0]), int(parts[1])
        except (ValueError, IndexError):
            pass

    # Handle numeric (101 = floor 1, position 01)
    try:
        unit_num = int(unit_clean.split("-")[0] if "-" in unit_clean else unit_clean)
        if unit_num >= 100:
            floor = unit_num // 100
            position = unit_num % 100
            return floor, position if position > 0 else 1
        return 0, unit_num
    except ValueError:
        pass

    return 0, 0


@router.get("", response_model=BuildingListResponse)
async def list_buildings(
    session: DbSession,
    current_user: CurrentUser,
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
) -> BuildingListResponse:
    """
    List all buildings with pagination.
    """
    # Get total count scoped to org
    count_query = select(func.count()).select_from(
        select(Building).where(Building.org_id == current_user.org_id).subquery()
    )
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = (
        select(Building)
        .where(Building.org_id == current_user.org_id)
        .order_by(Building.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )

    result = await session.execute(query)
    buildings = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return BuildingListResponse(
        items=[BuildingResponse.model_validate(b) for b in buildings],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{building_id}", response_model=BuildingResponse)
async def get_building(
    session: DbSession,
    current_user: CurrentUser,
    building_id: UUID,
) -> BuildingResponse:
    """Get a single building by ID."""
    query = select(Building).where(
        Building.id == building_id, Building.org_id == current_user.org_id
    )
    result = await session.execute(query)
    building = result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    return BuildingResponse.model_validate(building)


@router.get("/{building_id}/heatmap", response_model=BuildingHeatmapResponse)
async def get_building_heatmap(
    session: DbSession,
    current_user: CurrentUser,
    building_id: UUID,
) -> BuildingHeatmapResponse:
    """
    Get heatmap data for a building showing unit-level risk.

    Returns risk data for each unit based on ticket count,
    category priority, and ghost status.
    """
    # Get building scoped to org
    building_query = select(Building).where(
        Building.id == building_id, Building.org_id == current_user.org_id
    )
    building_result = await session.execute(building_query)
    building = building_result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Get all tickets for this building (scoped to org)
    tickets_query = select(Ticket).where(
        Ticket.building_id == building_id, Ticket.org_id == current_user.org_id
    )
    tickets_result = await session.execute(tickets_query)
    tickets = tickets_result.scalars().all()

    # Group tickets by unit
    unit_data: dict[str, dict] = defaultdict(lambda: {
        "ticket_count": 0,
        "open_ticket_count": 0,
        "max_priority": 0,
        "has_ghost": False,
        "categories": set(),
    })

    total_tickets = 0
    total_open = 0

    for ticket in tickets:
        total_tickets += 1
        unit_key = ticket.unit_id or "unassigned"
        unit_data[unit_key]["ticket_count"] += 1
        unit_data[unit_key]["categories"].add(ticket.category)

        # Check if open
        if ticket.status not in (TicketStatus.RESOLVED,):
            total_open += 1
            unit_data[unit_key]["open_ticket_count"] += 1

        # Update ghost status
        if ticket.is_ghost:
            unit_data[unit_key]["has_ghost"] = True

        # Update max priority
        try:
            cat = MaintenanceCategory(ticket.category)
            priority = CATEGORY_PRIORITY.get(cat, 0)
        except ValueError:
            priority = 0

        if priority > unit_data[unit_key]["max_priority"]:
            unit_data[unit_key]["max_priority"] = priority

    # Build unit risk data
    units = []
    for unit_id, data in unit_data.items():
        if unit_id == "unassigned":
            floor, position = 0, 0
        else:
            floor, position = parse_unit_position(
                unit_id,
                building.floor_count,
                building.units_per_floor
            )

        risk_level = get_risk_level(
            data["max_priority"],
            data["open_ticket_count"],
            data["has_ghost"],
        )

        units.append(UnitRiskData(
            unit_id=unit_id,
            floor=floor,
            position=position,
            ticket_count=data["ticket_count"],
            open_ticket_count=data["open_ticket_count"],
            max_priority=data["max_priority"],
            risk_level=risk_level,
            has_ghost=data["has_ghost"],
            categories=list(data["categories"]),
        ))

    # Sort units by floor (descending) then position
    units.sort(key=lambda u: (-u.floor, u.position))

    return BuildingHeatmapResponse(
        building_id=building.id,
        erp_id=building.erp_id,
        address=building.address,
        floor_count=building.floor_count,
        units_per_floor=building.units_per_floor,
        units=units,
        total_tickets=total_tickets,
        total_open_tickets=total_open,
    )
