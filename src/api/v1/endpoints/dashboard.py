"""Dashboard API endpoints for management overview."""

import io
import re
from collections import defaultdict
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.dashboard import (
    CategoryBreakdown,
    DashboardMapResponse,
    DashboardSummaryResponse,
    EvidenceReadiness,
    GhostTimelineEntry,
    InspectionEvidence,
    LiabilityCase,
    LiabilityShieldResponse,
    MapBuilding,
    RiskTrendPoint,
    RiskTrendResponse,
    StatusBreakdown,
    TicketEvidenceResponse,
    VendorAccountability,
    VendorAccountabilityResponse,
    VendorCategoryBreakdown,
    VendorCreateRequest,
    VendorDeepDiveResponse,
    AlternativeVendor,
    VendorInfo,
    VendorListResponse,
    VendorResponse,
)
from src.core.auth import AdminUser, CurrentUser, ManagerUser
from src.core.database import get_async_session
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Portfolio KPIs: total buildings, tickets by status/category, avg risk score."""
    org_id = current_user.org_id

    # Total buildings
    result = await session.execute(
        select(func.count(Building.id)).where(Building.org_id == org_id)
    )
    total_buildings = result.scalar() or 0

    # Total tickets
    result = await session.execute(
        select(func.count(Ticket.id)).where(Ticket.org_id == org_id)
    )
    total_tickets = result.scalar() or 0

    # Open tickets (not resolved)
    result = await session.execute(
        select(func.count(Ticket.id)).where(
            Ticket.org_id == org_id, Ticket.status != TicketStatus.RESOLVED
        )
    )
    open_tickets = result.scalar() or 0

    # Ghost tickets
    result = await session.execute(
        select(func.count(Ticket.id)).where(
            Ticket.org_id == org_id, Ticket.is_ghost.is_(True)
        )
    )
    ghost_tickets = result.scalar() or 0

    # Tickets by status
    result = await session.execute(
        select(Ticket.status, func.count(Ticket.id))
        .where(Ticket.org_id == org_id)
        .group_by(Ticket.status)
    )
    status_counts = {row[0].value: row[1] for row in result.all()}
    tickets_by_status = StatusBreakdown(
        detected=status_counts.get("detected", 0),
        assigned=status_counts.get("assigned", 0),
        inspected=status_counts.get("inspected", 0),
        resolved=status_counts.get("resolved", 0),
    )

    # Tickets by category (with ghost count per category)
    result = await session.execute(
        select(
            Ticket.category,
            func.count(Ticket.id),
            func.count(case((Ticket.is_ghost.is_(True), Ticket.id))),
        )
        .where(Ticket.org_id == org_id)
        .group_by(Ticket.category)
        .order_by(func.count(Ticket.id).desc())
    )
    tickets_by_category = [
        CategoryBreakdown(category=row[0], count=row[1], ghost_count=row[2])
        for row in result.all()
    ]

    # Average risk score
    result = await session.execute(
        select(func.avg(Building.risk_score)).where(Building.org_id == org_id)
    )
    avg_risk_score = round(result.scalar() or 0.0, 1)

    # High risk buildings (risk_score > 60)
    result = await session.execute(
        select(func.count(Building.id)).where(
            Building.org_id == org_id, Building.risk_score > 60
        )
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
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Buildings with coordinates and risk data for Leaflet map."""
    org_id = current_user.org_id

    # Get buildings with aggregated ticket stats scoped to org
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
        .where(Building.org_id == org_id)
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

        # Get most recent inspection date for this building
        insp_result = await session.execute(
            select(func.max(Inspection.created_at))
            .join(Ticket, Inspection.ticket_id == Ticket.id)
            .where(Ticket.building_id == row.id)
        )
        last_inspection_date = insp_result.scalar()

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
                last_inspection_date=last_inspection_date,
            )
        )

    return DashboardMapResponse(buildings=buildings)


@router.get("/risk-trend", response_model=RiskTrendResponse)
async def get_risk_trend(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Monthly risk trend over last 6 months."""
    org_id = current_user.org_id
    six_months_ago = datetime.utcnow() - timedelta(days=180)

    result = await session.execute(
        select(Ticket.ticket_created_at, Ticket.is_ghost, Building.risk_score)
        .join(Building, Ticket.building_id == Building.id)
        .where(Ticket.org_id == org_id, Ticket.ticket_created_at >= six_months_ago)
        .order_by(Ticket.ticket_created_at)
    )
    rows = result.all()

    # Group by month in Python (avoids SQLite date_trunc compatibility issues)
    monthly: dict[str, dict] = defaultdict(
        lambda: {"new": 0, "ghost": 0, "risks": []}
    )
    for created_at, is_ghost, risk_score in rows:
        month = created_at.strftime("%Y-%m")
        monthly[month]["new"] += 1
        if is_ghost:
            monthly[month]["ghost"] += 1
        monthly[month]["risks"].append(risk_score)

    trend = [
        RiskTrendPoint(
            month=month,
            new_tickets=data["new"],
            ghost_tickets=data["ghost"],
            avg_risk=round(
                sum(data["risks"]) / len(data["risks"]), 1
            )
            if data["risks"]
            else 0,
        )
        for month, data in sorted(monthly.items())
    ]

    return RiskTrendResponse(trend=trend)


@router.get("/liability-shield", response_model=LiabilityShieldResponse)
async def get_liability_shield(
    current_user: CurrentUser,
    vendor_id: UUID | None = None,
    building_id: UUID | None = None,
    session: AsyncSession = Depends(get_async_session),
):
    """LEGAL_MOLD cases with evidence completeness tracking. Optional vendor_id/building_id filter."""
    org_id = current_user.org_id

    # Get LEGAL_MOLD tickets with building info scoped to org
    stmt = (
        select(Ticket)
        .where(Ticket.category == "LEGAL_MOLD", Ticket.org_id == org_id)
        .options(selectinload(Ticket.building), selectinload(Ticket.inspections))
        .order_by(Ticket.ticket_created_at.desc())
    )
    if vendor_id is not None:
        stmt = stmt.where(Ticket.vendor_id == vendor_id)
    if building_id is not None:
        stmt = stmt.where(Ticket.building_id == building_id)
    result = await session.execute(stmt)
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
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Vendor ghost rate analysis for accountability tracking."""
    org_id = current_user.org_id

    # Get all vendors with their tickets and inspections scoped to org
    result = await session.execute(
        select(Vendor)
        .where(Vendor.org_id == org_id)
        .options(
            selectinload(Vendor.tickets).selectinload(Ticket.inspections)
        )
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

        # Estimated ghost cost from inspection metadata
        ghost_cost = 0.0
        has_cost_data = False
        for t in vendor.tickets:
            if t.is_ghost:
                for insp in t.inspections:
                    if insp.metadata_ and "estimated_cost" in insp.metadata_:
                        try:
                            ghost_cost += float(insp.metadata_["estimated_cost"])
                            has_cost_data = True
                        except (ValueError, TypeError):
                            pass

        vendor_stats.append(
            VendorAccountability(
                vendor_id=vendor.id,
                vendor_name=vendor.name,
                total_tickets=total,
                ghost_count=ghost_count,
                ghost_rate_pct=ghost_rate,
                estimated_ghost_cost=round(ghost_cost, 2) if has_cost_data else None,
                categories=categories,
            )
        )

    # Sort by ghost_rate descending
    vendor_stats.sort(key=lambda v: v.ghost_rate_pct, reverse=True)

    # Portfolio average ghost rate
    total_all_tickets = sum(v.total_tickets for v in vendor_stats)
    total_all_ghosts = sum(v.ghost_count for v in vendor_stats)
    portfolio_avg = round(total_all_ghosts / total_all_tickets * 100, 1) if total_all_tickets > 0 else 0.0

    return VendorAccountabilityResponse(
        vendors=vendor_stats,
        portfolio_avg_ghost_rate=portfolio_avg,
    )


@router.get("/vendors", response_model=VendorListResponse)
async def list_vendors(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """List all vendors."""
    result = await session.execute(
        select(Vendor).where(Vendor.org_id == current_user.org_id).order_by(Vendor.name)
    )
    vendors = result.scalars().all()
    return VendorListResponse(
        vendors=[VendorResponse.model_validate(v) for v in vendors]
    )


@router.post("/vendors", response_model=VendorResponse, status_code=201)
async def create_vendor(
    request: VendorCreateRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new vendor."""
    org_id = current_user.org_id

    # Check for duplicate name within org
    result = await session.execute(
        select(Vendor).where(Vendor.name == request.name, Vendor.org_id == org_id)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail=f"Vendor '{request.name}' already exists")

    vendor = Vendor(
        name=request.name,
        contact_email=request.contact_email,
        phone=request.phone,
        specializations=request.specializations,
        org_id=org_id,
    )
    session.add(vendor)
    await session.flush()
    return VendorResponse.model_validate(vendor)


# --- Vendor Deep-Dive ---


def _compute_ghost_cost(tickets: list) -> float | None:
    """Sum estimated_cost from inspection metadata on ghost tickets."""
    cost = 0.0
    has_data = False
    for t in tickets:
        if t.is_ghost:
            for insp in t.inspections:
                if insp.metadata_ and "estimated_cost" in insp.metadata_:
                    try:
                        cost += float(insp.metadata_["estimated_cost"])
                        has_data = True
                    except (ValueError, TypeError):
                        pass
    return round(cost, 2) if has_data else None


@router.get("/vendors/{vendor_id}/deep-dive", response_model=VendorDeepDiveResponse)
async def get_vendor_deep_dive(
    vendor_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Vendor deep-dive: recurrence gap, ghost cost, alternative vendors."""
    org_id = current_user.org_id

    result = await session.execute(
        select(Vendor)
        .where(Vendor.id == vendor_id, Vendor.org_id == org_id)
        .options(
            selectinload(Vendor.tickets).selectinload(Ticket.inspections)
        )
    )
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    total = len(vendor.tickets)
    ghost_count = sum(1 for t in vendor.tickets if t.is_ghost)
    ghost_rate = round(ghost_count / total * 100, 1) if total > 0 else 0.0

    # Category breakdown + strengths (0% ghost in category)
    cat_total: dict[str, int] = {}
    cat_ghost: dict[str, int] = {}
    for t in vendor.tickets:
        cat_total[t.category] = cat_total.get(t.category, 0) + 1
        if t.is_ghost:
            cat_ghost[t.category] = cat_ghost.get(t.category, 0) + 1

    categories = [
        VendorCategoryBreakdown(category=cat, count=count)
        for cat, count in sorted(cat_total.items(), key=lambda x: -x[1])
    ]
    category_strengths = [
        VendorCategoryBreakdown(category=cat, count=count)
        for cat, count in sorted(cat_total.items(), key=lambda x: -x[1])
        if cat_ghost.get(cat, 0) == 0
    ]

    # Ghost cost
    estimated_ghost_cost = _compute_ghost_cost(vendor.tickets)

    # Avg recurrence gap
    gaps: list[int] = []
    ghost_tickets = [t for t in vendor.tickets if t.is_ghost and t.ghost_related_ids]
    if ghost_tickets:
        all_related_ids: set[UUID] = set()
        for gt in ghost_tickets:
            if isinstance(gt.ghost_related_ids, list):
                for rid in gt.ghost_related_ids:
                    all_related_ids.add(UUID(str(rid)) if not isinstance(rid, UUID) else rid)

        if all_related_ids:
            result = await session.execute(
                select(Ticket.id, Ticket.ticket_created_at)
                .where(Ticket.id.in_(list(all_related_ids)))
            )
            related_dates = {row.id: row.ticket_created_at for row in result.all()}

            for gt in ghost_tickets:
                if isinstance(gt.ghost_related_ids, list):
                    for rid in gt.ghost_related_ids:
                        rid_uuid = UUID(str(rid)) if not isinstance(rid, UUID) else rid
                        if rid_uuid in related_dates:
                            gap = abs((gt.ticket_created_at - related_dates[rid_uuid]).days)
                            gaps.append(gap)

    avg_recurrence_gap_days = round(sum(gaps) / len(gaps), 1) if gaps else None

    # Alternative vendors with lower ghost rate in same categories
    vendor_cats = set(t.category for t in vendor.tickets)
    result = await session.execute(
        select(Vendor)
        .where(Vendor.id != vendor_id, Vendor.org_id == org_id)
        .options(selectinload(Vendor.tickets))
    )
    other_vendors = result.scalars().all()

    alternatives: list[AlternativeVendor] = []
    for ov in other_vendors:
        ov_cats_in_common: set[str] = set()
        ov_total_in_cats = 0
        ov_ghost_in_cats = 0
        for t in ov.tickets:
            if t.category in vendor_cats:
                ov_cats_in_common.add(t.category)
                ov_total_in_cats += 1
                if t.is_ghost:
                    ov_ghost_in_cats += 1

        if ov_cats_in_common and ov_total_in_cats > 0:
            ov_ghost_rate = round(ov_ghost_in_cats / ov_total_in_cats * 100, 1)
            if ov_ghost_rate < ghost_rate:
                alternatives.append(AlternativeVendor(
                    vendor_id=ov.id,
                    vendor_name=ov.name,
                    ghost_rate_pct=ov_ghost_rate,
                    shared_categories=sorted(ov_cats_in_common),
                    total_tickets_in_categories=ov_total_in_cats,
                ))

    alternatives.sort(key=lambda a: a.ghost_rate_pct)

    return VendorDeepDiveResponse(
        vendor_id=vendor.id,
        vendor_name=vendor.name,
        total_tickets=total,
        ghost_count=ghost_count,
        ghost_rate_pct=ghost_rate,
        estimated_ghost_cost=estimated_ghost_cost,
        avg_recurrence_gap_days=avg_recurrence_gap_days,
        categories=categories,
        category_strengths=category_strengths,
        alternative_vendors=alternatives,
    )


# --- Ticket Evidence Detail ---

_TENANT_KEYWORDS = re.compile(
    r"(mieter|bewohner|tenant|mieterin|interview|befragung|aussage|angabe)",
    re.IGNORECASE,
)

_NLP_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "LEGAL_MOLD": ["schimmel", "mold", "feuchtigkeit", "moisture"],
    "MEP_PLUMBING": ["rohr", "wasser", "abwasser", "pipe", "plumbing"],
    "MEP_HEATING": ["heizung", "heating", "thermostat", "boiler"],
    "MEP_ELECTRIC": ["elektr", "strom", "steckdose", "licht", "electric"],
    "STRUCTURAL_ROOF": ["dach", "roof", "fassade", "rinne"],
}


def _extract_nlp_keywords(category: str, description: str) -> list[str]:
    """Extract NLP keywords relevant to this ticket's category from its description."""
    keywords = _NLP_CATEGORY_KEYWORDS.get(category, [])
    desc_lower = description.lower()
    return [kw for kw in keywords if kw in desc_lower]


def _check_tenant_statement(notes: str | None) -> bool:
    """Check if inspection notes contain tenant statement keywords."""
    if not notes:
        return False
    return bool(_TENANT_KEYWORDS.search(notes))


async def _build_ticket_evidence(
    ticket: Ticket,
    session: AsyncSession,
) -> TicketEvidenceResponse:
    """Build the full evidence response for a ticket. Reused by evidence + report endpoints."""
    # Build inspections list sorted by created_at desc
    inspections = sorted(ticket.inspections, key=lambda i: i.created_at, reverse=True)
    inspection_list = [
        InspectionEvidence.model_validate(insp) for insp in inspections
    ]

    # Evidence readiness
    has_inspection = len(inspections) > 0
    has_moisture = any(
        insp.metadata_ and "moisture_level" in insp.metadata_
        for insp in inspections
    )
    has_photos = any(
        insp.photo_urls and len(insp.photo_urls) > 0
        for insp in inspections
    )
    has_tenant_statement = any(
        _check_tenant_statement(insp.notes) for insp in inspections
    )

    criteria = [has_inspection, has_moisture, has_photos, has_tenant_statement]
    completion_pct = round(sum(1 for c in criteria if c) / len(criteria) * 100, 1)
    level = "green" if completion_pct >= 75 else ("yellow" if completion_pct >= 33 else "red")

    evidence_readiness = EvidenceReadiness(
        has_inspection=has_inspection,
        has_moisture_reading=has_moisture,
        has_photos=has_photos,
        has_tenant_statement=has_tenant_statement,
        completion_pct=completion_pct,
        level=level,
    )

    # Ghost timeline
    ghost_timeline: list[GhostTimelineEntry] = []
    if ticket.is_ghost and ticket.ghost_related_ids:
        raw_ids = ticket.ghost_related_ids
        if isinstance(raw_ids, list) and raw_ids:
            # Convert string UUIDs to UUID objects for SQLAlchemy binding
            related_ids = [UUID(str(rid)) if not isinstance(rid, UUID) else rid for rid in raw_ids]
            result = await session.execute(
                select(Ticket)
                .where(Ticket.id.in_(related_ids))
                .options(
                    selectinload(Ticket.inspections),
                    selectinload(Ticket.vendor),
                )
                .order_by(Ticket.ticket_created_at.asc())
            )
            related_tickets = result.scalars().all()

            for rt in related_tickets:
                first_insp = (
                    sorted(rt.inspections, key=lambda i: i.created_at)[0]
                    if rt.inspections
                    else None
                )
                ghost_timeline.append(
                    GhostTimelineEntry(
                        ticket_id=rt.id,
                        description=rt.description_clean,
                        category=rt.category,
                        status=rt.status.value,
                        ticket_created_at=rt.ticket_created_at,
                        vendor_name=rt.vendor.name if rt.vendor else None,
                        has_inspection=len(rt.inspections) > 0,
                        inspection_notes=first_insp.notes if first_insp else None,
                        inspection_date=first_insp.created_at if first_insp else None,
                        nlp_keywords=_extract_nlp_keywords(rt.category, rt.description_clean),
                    )
                )

    # Append current ticket to timeline
    if ticket.is_ghost:
        first_insp = (
            sorted(ticket.inspections, key=lambda i: i.created_at)[0]
            if ticket.inspections
            else None
        )
        ghost_timeline.append(
            GhostTimelineEntry(
                ticket_id=ticket.id,
                description=ticket.description_clean,
                category=ticket.category,
                status=ticket.status.value,
                ticket_created_at=ticket.ticket_created_at,
                vendor_name=ticket.vendor.name if ticket.vendor else None,
                has_inspection=has_inspection,
                inspection_notes=first_insp.notes if first_insp else None,
                inspection_date=first_insp.created_at if first_insp else None,
                nlp_keywords=_extract_nlp_keywords(ticket.category, ticket.description_clean),
            )
        )

    # Vendor info
    vendor_info = VendorInfo.model_validate(ticket.vendor) if ticket.vendor else None

    return TicketEvidenceResponse(
        ticket_id=ticket.id,
        description=ticket.description_clean,
        category=ticket.category,
        status=ticket.status.value,
        is_ghost=ticket.is_ghost,
        human_flagged=ticket.human_flagged,
        unit_id=ticket.unit_id,
        ticket_created_at=ticket.ticket_created_at,
        building_id=ticket.building.id,
        building_erp_id=ticket.building.erp_id,
        building_address=ticket.building.address,
        floor_count=ticket.building.floor_count,
        units_per_floor=ticket.building.units_per_floor,
        inspections=inspection_list,
        ghost_timeline=ghost_timeline,
        evidence_readiness=evidence_readiness,
        vendor=vendor_info,
    )


@router.get("/tickets/{ticket_id}/evidence", response_model=TicketEvidenceResponse)
async def get_ticket_evidence(
    ticket_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Full evidence view for a single ticket."""
    result = await session.execute(
        select(Ticket)
        .where(Ticket.id == ticket_id, Ticket.org_id == current_user.org_id)
        .options(
            selectinload(Ticket.building),
            selectinload(Ticket.inspections),
            selectinload(Ticket.vendor),
        )
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return await _build_ticket_evidence(ticket, session)


@router.post("/tickets/{ticket_id}/report")
async def generate_ticket_report(
    ticket_id: UUID,
    current_user: ManagerUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Generate a PDF evidence report for a ticket."""
    from fpdf import FPDF

    result = await session.execute(
        select(Ticket)
        .where(Ticket.id == ticket_id, Ticket.org_id == current_user.org_id)
        .options(
            selectinload(Ticket.building),
            selectinload(Ticket.inspections),
            selectinload(Ticket.vendor),
        )
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    evidence = await _build_ticket_evidence(ticket, session)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Ticket Evidence Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Ticket: {evidence.ticket_id}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Building: {evidence.building_address}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Category: {evidence.category} | Status: {evidence.status}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Description: {evidence.description}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Evidence readiness
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Evidence Readiness", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    r = evidence.evidence_readiness
    pdf.cell(0, 6, f"Completion: {r.completion_pct}% ({r.level})", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Inspection: {'Yes' if r.has_inspection else 'No'} | Moisture: {'Yes' if r.has_moisture_reading else 'No'} | Photos: {'Yes' if r.has_photos else 'No'} | Tenant Statement: {'Yes' if r.has_tenant_statement else 'No'}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Inspections
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"Inspections ({len(evidence.inspections)})", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for insp in evidence.inspections:
        pdf.cell(0, 6, f"Date: {insp.created_at.strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
        if insp.notes:
            pdf.multi_cell(0, 5, f"Notes: {insp.notes}")
        if insp.metadata:
            pdf.cell(0, 6, f"Metadata: {insp.metadata}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # Ghost timeline
    if evidence.ghost_timeline:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, f"Ghost Timeline ({len(evidence.ghost_timeline)} entries)", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        for entry in evidence.ghost_timeline:
            pdf.cell(0, 6, f"{entry.ticket_created_at.strftime('%Y-%m-%d')} | {entry.category} | {entry.status}", new_x="LMARGIN", new_y="NEXT")
            pdf.cell(0, 6, f"  {entry.description}", new_x="LMARGIN", new_y="NEXT")
            if entry.vendor_name:
                pdf.cell(0, 6, f"  Vendor: {entry.vendor_name}", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)

    pdf_bytes = pdf.output()
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=ticket_{ticket_id}_report.pdf"},
    )
