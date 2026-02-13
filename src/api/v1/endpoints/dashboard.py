"""Dashboard API endpoints for management overview."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.dashboard import (
    CategoryBreakdown,
    DashboardMapResponse,
    DashboardSummaryResponse,
    LiabilityCase,
    LiabilityShieldResponse,
    MapBuilding,
    StatusBreakdown,
    VendorAccountability,
    VendorAccountabilityResponse,
    VendorCategoryBreakdown,
    VendorCreateRequest,
    VendorListResponse,
    VendorResponse,
)
from src.core.database import get_async_session
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    session: AsyncSession = Depends(get_async_session),
):
    """Portfolio KPIs: total buildings, tickets by status/category, avg risk score."""
    # Total buildings
    result = await session.execute(select(func.count(Building.id)))
    total_buildings = result.scalar() or 0

    # Total tickets
    result = await session.execute(select(func.count(Ticket.id)))
    total_tickets = result.scalar() or 0

    # Open tickets (not resolved)
    result = await session.execute(
        select(func.count(Ticket.id)).where(Ticket.status != TicketStatus.RESOLVED)
    )
    open_tickets = result.scalar() or 0

    # Ghost tickets
    result = await session.execute(
        select(func.count(Ticket.id)).where(Ticket.is_ghost.is_(True))
    )
    ghost_tickets = result.scalar() or 0

    # Tickets by status
    result = await session.execute(
        select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
    )
    status_counts = {row[0].value: row[1] for row in result.all()}
    tickets_by_status = StatusBreakdown(
        detected=status_counts.get("detected", 0),
        assigned=status_counts.get("assigned", 0),
        inspected=status_counts.get("inspected", 0),
        resolved=status_counts.get("resolved", 0),
    )

    # Tickets by category
    result = await session.execute(
        select(Ticket.category, func.count(Ticket.id))
        .group_by(Ticket.category)
        .order_by(func.count(Ticket.id).desc())
    )
    tickets_by_category = [
        CategoryBreakdown(category=row[0], count=row[1]) for row in result.all()
    ]

    # Average risk score
    result = await session.execute(select(func.avg(Building.risk_score)))
    avg_risk_score = round(result.scalar() or 0.0, 1)

    # High risk buildings (risk_score > 60)
    result = await session.execute(
        select(func.count(Building.id)).where(Building.risk_score > 60)
    )
    high_risk_building_count = result.scalar() or 0

    return DashboardSummaryResponse(
        total_buildings=total_buildings,
        total_tickets=total_tickets,
        open_tickets=open_tickets,
        ghost_tickets=ghost_tickets,
        tickets_by_status=tickets_by_status,
        tickets_by_category=tickets_by_category,
        avg_risk_score=avg_risk_score,
        high_risk_building_count=high_risk_building_count,
    )


@router.get("/map", response_model=DashboardMapResponse)
async def get_dashboard_map(
    session: AsyncSession = Depends(get_async_session),
):
    """Buildings with coordinates and risk data for Leaflet map."""
    # Get buildings with aggregated ticket stats
    result = await session.execute(
        select(
            Building.id,
            Building.erp_id,
            Building.address,
            Building.latitude,
            Building.longitude,
            Building.risk_score,
            func.count(
                case((Ticket.status != TicketStatus.RESOLVED, Ticket.id))
            ).label("open_ticket_count"),
            func.count(
                case((Ticket.is_ghost.is_(True), Ticket.id))
            ).label("ghost_ticket_count"),
        )
        .outerjoin(Ticket, Building.id == Ticket.building_id)
        .group_by(Building.id)
    )
    rows = result.all()

    buildings = []
    for row in rows:
        # Get top category for this building
        cat_result = await session.execute(
            select(Ticket.category)
            .where(
                Ticket.building_id == row.id,
                Ticket.status != TicketStatus.RESOLVED,
            )
            .group_by(Ticket.category)
            .order_by(func.count(Ticket.id).desc())
            .limit(1)
        )
        top_category = cat_result.scalar()

        buildings.append(
            MapBuilding(
                id=row.id,
                erp_id=row.erp_id,
                address=row.address,
                latitude=row.latitude,
                longitude=row.longitude,
                risk_score=row.risk_score,
                open_ticket_count=row.open_ticket_count,
                ghost_ticket_count=row.ghost_ticket_count,
                top_category=top_category,
            )
        )

    return DashboardMapResponse(buildings=buildings)


@router.get("/liability-shield", response_model=LiabilityShieldResponse)
async def get_liability_shield(
    session: AsyncSession = Depends(get_async_session),
):
    """LEGAL_MOLD cases with evidence completeness tracking."""
    # Get all LEGAL_MOLD tickets with building info
    result = await session.execute(
        select(Ticket)
        .where(Ticket.category == "LEGAL_MOLD")
        .options(selectinload(Ticket.building), selectinload(Ticket.inspections))
        .order_by(Ticket.ticket_created_at.desc())
    )
    tickets = result.scalars().all()

    cases = []
    total_completion = 0.0

    for ticket in tickets:
        has_inspection = len(ticket.inspections) > 0

        # Check for moisture reading in inspection metadata
        has_moisture_reading = False
        has_photos = False
        for insp in ticket.inspections:
            if insp.metadata_ and "moisture_level" in insp.metadata_:
                has_moisture_reading = True
            if insp.photo_urls and len(insp.photo_urls) > 0:
                has_photos = True

        # Calculate evidence completion: 3 criteria equally weighted
        evidence_items = [has_inspection, has_moisture_reading, has_photos]
        evidence_completion_pct = round(
            sum(1 for e in evidence_items if e) / len(evidence_items) * 100, 1
        )
        total_completion += evidence_completion_pct

        cases.append(
            LiabilityCase(
                ticket_id=ticket.id,
                building_id=ticket.building_id,
                building_address=ticket.building.address if ticket.building else "Unknown",
                unit_id=ticket.unit_id,
                description=ticket.description_clean,
                status=ticket.status.value,
                is_ghost=ticket.is_ghost,
                human_flagged=ticket.human_flagged,
                has_inspection=has_inspection,
                has_moisture_reading=has_moisture_reading,
                has_photos=has_photos,
                evidence_completion_pct=evidence_completion_pct,
                ticket_created_at=ticket.ticket_created_at,
            )
        )

    avg_evidence = round(total_completion / len(cases), 1) if cases else 0.0

    return LiabilityShieldResponse(
        total_cases=len(cases),
        avg_evidence_completion=avg_evidence,
        cases=cases,
    )


@router.get("/vendor-accountability", response_model=VendorAccountabilityResponse)
async def get_vendor_accountability(
    session: AsyncSession = Depends(get_async_session),
):
    """Vendor ghost rate analysis for accountability tracking."""
    # Get all vendors with their tickets
    result = await session.execute(
        select(Vendor).options(selectinload(Vendor.tickets))
    )
    vendors = result.scalars().all()

    vendor_stats = []
    for vendor in vendors:
        total = len(vendor.tickets)
        if total == 0:
            continue

        ghost_count = sum(1 for t in vendor.tickets if t.is_ghost)
        ghost_rate = round(ghost_count / total * 100, 1)

        # Category breakdown
        cat_counts: dict[str, int] = {}
        for t in vendor.tickets:
            cat_counts[t.category] = cat_counts.get(t.category, 0) + 1

        categories = [
            VendorCategoryBreakdown(category=cat, count=count)
            for cat, count in sorted(cat_counts.items(), key=lambda x: -x[1])
        ]

        vendor_stats.append(
            VendorAccountability(
                vendor_id=vendor.id,
                vendor_name=vendor.name,
                total_tickets=total,
                ghost_count=ghost_count,
                ghost_rate_pct=ghost_rate,
                categories=categories,
            )
        )

    # Sort by ghost_rate descending
    vendor_stats.sort(key=lambda v: v.ghost_rate_pct, reverse=True)

    return VendorAccountabilityResponse(vendors=vendor_stats)


@router.get("/vendors", response_model=VendorListResponse)
async def list_vendors(
    session: AsyncSession = Depends(get_async_session),
):
    """List all vendors."""
    result = await session.execute(
        select(Vendor).order_by(Vendor.name)
    )
    vendors = result.scalars().all()
    return VendorListResponse(
        vendors=[VendorResponse.model_validate(v) for v in vendors]
    )


@router.post("/vendors", response_model=VendorResponse, status_code=201)
async def create_vendor(
    request: VendorCreateRequest,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new vendor."""
    # Check for duplicate name
    result = await session.execute(
        select(Vendor).where(Vendor.name == request.name)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail=f"Vendor '{request.name}' already exists")

    vendor = Vendor(
        name=request.name,
        contact_email=request.contact_email,
        phone=request.phone,
        specializations=request.specializations,
    )
    session.add(vendor)
    await session.flush()
    return VendorResponse.model_validate(vendor)
