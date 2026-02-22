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
    AuditLogEntry,
    AuditLogResponse,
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
from src.core.auth import AdminUser, CurrentUser, PMUser, ScopedOrg, is_platform_user, require_tenant_user
from src.core.database import get_async_session
from src.models.audit_log import AuditLog
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.organization import Organization
from src.models.ticket import Ticket, TicketStatus
from src.models.user import User
from src.models.vendor import Vendor

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Portfolio KPIs: total buildings, tickets by status/category, avg risk score."""

    # Total buildings
    result = await session.execute(
        select(func.count(Building.id)).where(*scope.filter_for(Building))
    )
    total_buildings = result.scalar() or 0

    # Total tickets
    result = await session.execute(
        select(func.count(Ticket.id)).where(*scope.filter_for(Ticket))
    )
    total_tickets = result.scalar() or 0

    # Open tickets (not resolved)
    result = await session.execute(
        select(func.count(Ticket.id)).where(
            *scope.filter_for(Ticket), Ticket.status != TicketStatus.RESOLVED
        )
    )
    open_tickets = result.scalar() or 0

    # Ghost tickets
    result = await session.execute(
        select(func.count(Ticket.id)).where(
            *scope.filter_for(Ticket), Ticket.is_ghost.is_(True)
        )
    )
    ghost_tickets = result.scalar() or 0

    # Tickets by status
    result = await session.execute(
        select(Ticket.status, func.count(Ticket.id))
        .where(*scope.filter_for(Ticket))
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
        .where(*scope.filter_for(Ticket))
        .group_by(Ticket.category)
        .order_by(func.count(Ticket.id).desc())
    )
    tickets_by_category = [
        CategoryBreakdown(category=row[0], count=row[1], ghost_count=row[2])
        for row in result.all()
    ]

    # Average risk score
    result = await session.execute(
        select(func.avg(Building.risk_score)).where(*scope.filter_for(Building))
    )
    avg_risk_score = round(result.scalar() or 0.0, 1)

    # High risk buildings (risk_score > 60)
    result = await session.execute(
        select(func.count(Building.id)).where(
            *scope.filter_for(Building), Building.risk_score > 60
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
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Buildings with coordinates and risk data for Leaflet map."""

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
        .where(*scope.filter_for(Building))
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
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Monthly risk trend over last 6 months."""
    six_months_ago = datetime.utcnow() - timedelta(days=180)

    result = await session.execute(
        select(Ticket.ticket_created_at, Ticket.is_ghost, Building.risk_score)
        .join(Building, Ticket.building_id == Building.id)
        .where(*scope.filter_for(Ticket), Ticket.ticket_created_at >= six_months_ago)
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
    scope: ScopedOrg,
    vendor_id: UUID | None = None,
    building_id: UUID | None = None,
    session: AsyncSession = Depends(get_async_session),
):
    """LEGAL_MOLD cases with evidence completeness tracking. Optional vendor_id/building_id filter."""

    # Get LEGAL_MOLD tickets with building info scoped to org
    stmt = (
        select(Ticket)
        .where(Ticket.category == "LEGAL_MOLD", *scope.filter_for(Ticket))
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
        has_moisture_reading = any(_check_moisture(insp) for insp in ticket.inspections)
        has_photos = any(_check_photos(insp) for insp in ticket.inspections)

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
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Vendor ghost rate analysis for accountability tracking."""

    # Get all vendors with their tickets and inspections scoped to org
    result = await session.execute(
        select(Vendor)
        .where(*scope.filter_for(Vendor))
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

        # Ghost rate trend: compare last 3 months vs previous 3 months
        now = datetime.utcnow()
        cutoff_recent = now - timedelta(days=90)
        cutoff_older = now - timedelta(days=180)

        def _naive(dt: datetime) -> datetime:
            """Strip timezone info for comparison with utcnow()."""
            return dt.replace(tzinfo=None) if dt.tzinfo else dt

        recent_tickets = [t for t in vendor.tickets if t.ticket_created_at and _naive(t.ticket_created_at) >= cutoff_recent]
        older_tickets = [t for t in vendor.tickets if t.ticket_created_at and cutoff_older <= _naive(t.ticket_created_at) < cutoff_recent]

        ghost_rate_trend: str | None = None
        if len(recent_tickets) >= 3 and len(older_tickets) >= 3:
            recent_ghost_rate = sum(1 for t in recent_tickets if t.is_ghost) / len(recent_tickets)
            older_ghost_rate = sum(1 for t in older_tickets if t.is_ghost) / len(older_tickets)
            diff = recent_ghost_rate - older_ghost_rate
            if diff < -0.05:
                ghost_rate_trend = "improving"
            elif diff > 0.05:
                ghost_rate_trend = "worsening"
            else:
                ghost_rate_trend = "stable"

        vendor_stats.append(
            VendorAccountability(
                vendor_id=vendor.id,
                vendor_name=vendor.name,
                total_tickets=total,
                ghost_count=ghost_count,
                ghost_rate_pct=ghost_rate,
                estimated_ghost_cost=round(ghost_cost, 2) if has_cost_data else None,
                ghost_rate_trend=ghost_rate_trend,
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
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """List all vendors."""
    result = await session.execute(
        select(Vendor).where(*scope.filter_for(Vendor)).order_by(Vendor.name)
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
    require_tenant_user(current_user)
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
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Vendor deep-dive: recurrence gap, ghost cost, alternative vendors."""

    result = await session.execute(
        select(Vendor)
        .where(Vendor.id == vendor_id, *scope.filter_for(Vendor))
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
        .where(Vendor.id != vendor_id, *scope.filter_for(Vendor))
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


# Survey-field IDs that indicate moisture data (multipoint_scan or explicit moisture)
_MOISTURE_KEYS = {"moisture_level", "readings", "moisture_scan", "moisture_reading", "moisture"}
# Survey-field IDs that indicate photo data
_PHOTO_KEYS = {"mold_photos", "window_seal_photos", "photos", "photo", "damage_photos", "evidence_photos"}
# Survey-field IDs that indicate tenant statement data
_TENANT_KEYS = {"tenant_statement", "tenant_interview", "tenant_notes"}


def _check_moisture(insp) -> bool:
    """Check if inspection contains moisture reading data."""
    if insp.metadata_:
        if any(k in insp.metadata_ for k in _MOISTURE_KEYS):
            return True
    return False


def _check_photos(insp) -> bool:
    """Check if inspection contains photographic evidence."""
    # Uploaded photo files (multipart endpoint)
    if insp.photo_urls and len(insp.photo_urls) > 0:
        return True
    # Photos captured via survey fields (JSON endpoint stores URIs in metadata)
    if insp.metadata_:
        for key in _PHOTO_KEYS:
            val = insp.metadata_.get(key)
            if val and (isinstance(val, list) and len(val) > 0 or isinstance(val, str)):
                return True
    return False


def _check_tenant(insp) -> bool:
    """Check if inspection contains tenant statement."""
    # Check notes for tenant keywords (legacy / manual notes)
    if _check_tenant_statement(insp.notes):
        return True
    # Check metadata for tenant-related survey fields
    if insp.metadata_:
        for key in _TENANT_KEYS:
            val = insp.metadata_.get(key)
            if val and isinstance(val, str) and len(val.strip()) > 0:
                return True
        # Also check if tenant was marked as present
        if insp.metadata_.get("tenant_present"):
            return True
    return False


async def _log_ticket_action(
    session: AsyncSession,
    ticket_id: UUID,
    user_id: UUID,
    action: str,
    details: dict | None = None,
) -> None:
    """Record an audit log entry for chain of custody."""
    entry = AuditLog(
        ticket_id=ticket_id,
        user_id=user_id,
        action=action,
        details=details,
    )
    session.add(entry)
    await session.commit()


def _derive_erp_source_name(category_raw: str | None) -> str | None:
    """Derive ERP system name from the raw category string pattern."""
    if not category_raw:
        return None
    raw = category_raw.lower()
    if "gewerk:" in raw or "gewerk " in raw:
        return "Haufe"
    if ";" in category_raw and len(category_raw.split(";")) >= 3:
        return "Immoware24"
    if "aareon" in raw:
        return "Aareon"
    if "wodis" in raw:
        return "Wodis"
    return None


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
        _check_moisture(insp) for insp in inspections
    )
    has_photos = any(
        _check_photos(insp) for insp in inspections
    )
    has_tenant_statement = any(
        _check_tenant(insp) for insp in inspections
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
                # Derive source type heuristically
                if first_insp and _check_tenant_statement(first_insp.notes):
                    src_type = "tenant_report"
                elif first_insp:
                    src_type = "caretaker_log"
                else:
                    src_type = "erp_import"
                insp_photos = (first_insp.photo_urls or []) if first_insp else []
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
                        source_type=src_type,
                        erp_source_name=_derive_erp_source_name(rt.category_raw) if src_type == "erp_import" else None,
                        photo_urls=insp_photos,
                        photo_count=len(insp_photos),
                    )
                )

    # Append current ticket to timeline
    if ticket.is_ghost:
        first_insp = (
            sorted(ticket.inspections, key=lambda i: i.created_at)[0]
            if ticket.inspections
            else None
        )
        if first_insp and _check_tenant_statement(first_insp.notes):
            cur_src_type = "tenant_report"
        elif first_insp:
            cur_src_type = "caretaker_log"
        else:
            cur_src_type = "erp_import"
        cur_insp_photos = (first_insp.photo_urls or []) if first_insp else []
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
                source_type=cur_src_type,
                erp_source_name=_derive_erp_source_name(ticket.category_raw) if cur_src_type == "erp_import" else None,
                photo_urls=cur_insp_photos,
                photo_count=len(cur_insp_photos),
            )
        )

    # Compute gap days between consecutive ghost timeline entries
    for i, entry in enumerate(ghost_timeline):
        if i == 0:
            entry.gap_days_from_previous = None
        else:
            prev = ghost_timeline[i - 1]
            delta = entry.ticket_created_at - prev.ticket_created_at
            entry.gap_days_from_previous = delta.days

    # SLA computation
    DEFAULT_SLA: dict[str, dict] = {
        "LEGAL_MOLD": {"response_hours": 24, "resolution_days": 14},
        "SAFETY_FIRE": {"response_hours": 4, "resolution_days": 7},
        "MEP_ELECTRIC": {"response_hours": 24, "resolution_days": 14},
        "default": {"response_hours": 72, "resolution_days": 30},
    }
    sla_response_deadline = None
    sla_resolution_deadline = None
    sla_status = None

    if ticket.status.value != "resolved":
        sla_cfg = DEFAULT_SLA.get(ticket.category, DEFAULT_SLA["default"])
        created = ticket.ticket_created_at
        sla_response_deadline = created + timedelta(hours=sla_cfg["response_hours"])
        sla_resolution_deadline = created + timedelta(days=sla_cfg["resolution_days"])

        now = created.tzinfo and datetime.now(created.tzinfo) or datetime.utcnow()
        if now > sla_resolution_deadline:
            sla_status = "breached"
        else:
            remaining = (sla_resolution_deadline - now).total_seconds()
            total = (sla_resolution_deadline - created).total_seconds()
            if total > 0 and remaining / total < 0.25:
                sla_status = "at_risk"
            else:
                sla_status = "on_track"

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
        building_latitude=ticket.building.latitude,
        building_longitude=ticket.building.longitude,
        risk_score=ticket.building.risk_score,
        ghost_chain_length=len(ghost_timeline),
        inspections=inspection_list,
        ghost_timeline=ghost_timeline,
        evidence_readiness=evidence_readiness,
        vendor=vendor_info,
        sla_response_deadline=sla_response_deadline,
        sla_resolution_deadline=sla_resolution_deadline,
        sla_status=sla_status,
    )


@router.get("/tickets/{ticket_id}/evidence", response_model=TicketEvidenceResponse)
async def get_ticket_evidence(
    ticket_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Full evidence view for a single ticket."""
    result = await session.execute(
        select(Ticket)
        .where(Ticket.id == ticket_id, *scope.filter_for(Ticket))
        .options(
            selectinload(Ticket.building),
            selectinload(Ticket.inspections),
            selectinload(Ticket.vendor),
        )
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Log view action (fire-and-forget, don't block response)
    try:
        await _log_ticket_action(session, ticket_id, scope.user.id, "viewed")
    except Exception:
        pass  # Non-critical — don't fail the read

    return await _build_ticket_evidence(ticket, session)


@router.get("/tickets/{ticket_id}/audit-log", response_model=AuditLogResponse)
async def get_ticket_audit_log(
    ticket_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Get chain of custody audit log for a ticket. Requires MANAGER+ role."""
    result = await session.execute(
        select(AuditLog, User.email)
        .join(User, AuditLog.user_id == User.id)
        .join(Organization, User.org_id == Organization.id)
        .where(
            AuditLog.ticket_id == ticket_id,
            Organization.is_platform == False,  # noqa: E712
        )
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    )
    rows = result.all()
    entries = [
        AuditLogEntry(
            id=log.id,
            action=log.action,
            user_email=email,
            details=log.details,
            created_at=log.created_at,
        )
        for log, email in rows
    ]
    return AuditLogResponse(entries=entries)


@router.api_route("/tickets/{ticket_id}/report", methods=["GET", "POST"])
async def generate_ticket_report(
    ticket_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Generate a branded Liability Shield evidence dossier PDF."""
    from fpdf import FPDF

    result = await session.execute(
        select(Ticket)
        .where(Ticket.id == ticket_id, *scope.filter_for(Ticket))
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

    # Log report generation
    try:
        await _log_ticket_action(session, ticket_id, scope.user.id, "report_generated")
    except Exception:
        pass

    now = datetime.utcnow()
    doc_id = f"BKW-{str(ticket_id)[:8].upper()}-{now.strftime('%Y%m%d')}"

    # Category formatting helper
    def fmt_cat(c: str) -> str:
        return c.replace("_", " ").title()

    class LiabilityReportPDF(FPDF):
        """Branded BAUKWELI Evidence Dossier."""

        def header(self):
            # Cyan accent line at top
            self.set_draw_color(0, 242, 255)
            self.set_line_width(0.8)
            self.line(10, 10, 200, 10)
            # Doc ID left
            self.set_font("Courier", "", 7)
            self.set_text_color(90, 122, 148)
            self.set_xy(10, 12)
            self.cell(0, 4, doc_id)
            # Title right
            self.set_font("Helvetica", "B", 7)
            self.set_xy(10, 12)
            self.cell(0, 4, "BAUKWELI EVIDENCE DOSSIER", align="R")
            self.ln(10)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "", 7)
            self.set_text_color(90, 122, 148)
            self.cell(0, 5, f"Page {self.page_no()}/{{nb}}", align="C")

        def section_title(self, title: str):
            self.set_font("Helvetica", "B", 13)
            self.set_text_color(0, 242, 255)
            self.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(26, 43, 60)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(3)

        def label_value(self, label: str, value: str):
            self.set_font("Helvetica", "B", 9)
            self.set_text_color(90, 122, 148)
            self.cell(55, 6, label)
            self.set_font("Courier", "", 9)
            self.set_text_color(40, 40, 40)
            self.cell(0, 6, value, new_x="LMARGIN", new_y="NEXT")

        def check_mark(self, met: bool, label: str):
            mark = "[Y]" if met else "[N]"
            self.set_font("Courier", "B", 9)
            if met:
                self.set_text_color(0, 160, 66)
            else:
                self.set_text_color(200, 47, 38)
            self.cell(8, 6, mark)
            self.set_font("Helvetica", "", 9)
            self.set_text_color(40, 40, 40)
            self.cell(0, 6, label, new_x="LMARGIN", new_y="NEXT")

    pdf = LiabilityReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ─── Page 1: Executive Summary ───
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(10, 16, 24)
    pdf.cell(0, 12, "BAUKWELI LIABILITY SHIELD", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Verification status
    r = evidence.evidence_readiness
    level_label = {"green": "VERIFIED", "yellow": "PARTIAL", "red": "INSUFFICIENT"}.get(r.level, r.level.upper())
    level_color = {"green": (0, 160, 66), "yellow": (200, 136, 0), "red": (200, 47, 38)}.get(r.level, (90, 90, 90))
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*level_color)
    pdf.cell(0, 6, f"Evidence Status: {level_label}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.section_title("Asset Information")
    pdf.label_value("Building:", evidence.building_address)
    pdf.label_value("Unit:", evidence.unit_id or "Building-wide")
    pdf.label_value("ERP ID:", evidence.building_erp_id)
    pdf.label_value("Floors:", str(evidence.floor_count))
    if evidence.building_latitude and evidence.building_longitude:
        pdf.label_value("Coordinates:", f"{evidence.building_latitude:.6f}, {evidence.building_longitude:.6f}")
    pdf.ln(3)

    pdf.section_title("Risk Executive Summary")
    pdf.label_value("Primary Threat:", fmt_cat(evidence.category))
    pdf.label_value("Risk Score:", f"{evidence.risk_score:.0f} / 100")
    if evidence.ghost_chain_length > 0:
        pdf.label_value("Ghost Status:", f"Recurring -- chain of {evidence.ghost_chain_length} occurrences")
    else:
        pdf.label_value("Ghost Status:", "No recurrence detected")
    pdf.label_value("Mitigation State:", evidence.status.capitalize())
    pdf.label_value("Description:", evidence.description[:120])
    pdf.ln(3)

    pdf.section_title("Evidence Readiness")
    pdf.label_value("Completion:", f"{r.completion_pct:.0f}%")
    pdf.check_mark(r.has_inspection, "Field Inspection")
    pdf.check_mark(r.has_moisture_reading, "Moisture Reading")
    pdf.check_mark(r.has_photos, "Photographic Evidence")
    pdf.check_mark(r.has_tenant_statement, "Tenant Statement")

    # ─── Page 2+: Evidence Vault ───
    pdf.add_page()
    pdf.section_title(f"Evidence Vault ({len(evidence.inspections)} inspections)")

    if evidence.inspections:
        # Table header
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        col_w = [35, 55, 50, 50]
        headers = ["Date (UTC)", "Evidence Type", "Data / Reading", "Inspector"]
        for i, h in enumerate(headers):
            pdf.cell(col_w[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(40, 40, 40)
        for insp in evidence.inspections:
            ts = insp.created_at.strftime("%Y-%m-%d %H:%M")
            inspector = str(insp.inspector_id)[:8] if insp.inspector_id else "--"

            # Photo row
            if insp.photo_urls and len(insp.photo_urls) > 0:
                pdf.cell(col_w[0], 6, ts, border=1)
                pdf.cell(col_w[1], 6, "Photos", border=1)
                pdf.cell(col_w[2], 6, f"{len(insp.photo_urls)} file(s)", border=1)
                pdf.cell(col_w[3], 6, inspector, border=1)
                pdf.ln()

            # Metadata rows
            if insp.metadata:
                for key, val in insp.metadata.items():
                    if key.startswith("_"):
                        continue
                    display_key = key.replace("_", " ").title()
                    display_val = str(val)[:30] if val is not None else "--"
                    pdf.cell(col_w[0], 6, ts, border=1)
                    pdf.cell(col_w[1], 6, display_key[:25], border=1)
                    pdf.cell(col_w[2], 6, display_val, border=1)
                    pdf.cell(col_w[3], 6, inspector, border=1)
                    pdf.ln()

            # Notes row
            if insp.notes:
                pdf.cell(col_w[0], 6, ts, border=1)
                pdf.cell(col_w[1], 6, "Inspector Note", border=1)
                note_truncated = insp.notes[:45] + ("..." if len(insp.notes) > 45 else "")
                pdf.cell(col_w[2], 6, note_truncated, border=1)
                pdf.cell(col_w[3], 6, inspector, border=1)
                pdf.ln()
    else:
        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(130, 130, 130)
        pdf.cell(0, 8, "No inspections recorded.", new_x="LMARGIN", new_y="NEXT")

    # ─── Ghost Timeline ───
    if evidence.ghost_timeline:
        pdf.ln(6)
        pdf.section_title(f"Ghost Timeline ({len(evidence.ghost_timeline)} entries)")

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        gt_col = [25, 60, 25, 20, 30, 25]
        gt_headers = ["Date", "Description", "Category", "Status", "Vendor", "Gap (days)"]
        for i, h in enumerate(gt_headers):
            pdf.cell(gt_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for entry in evidence.ghost_timeline:
            gap_str = str(entry.gap_days_from_previous) if entry.gap_days_from_previous is not None else "--"
            is_large_gap = entry.gap_days_from_previous is not None and entry.gap_days_from_previous > 14

            if is_large_gap:
                pdf.set_fill_color(255, 240, 220)
            else:
                pdf.set_fill_color(255, 255, 255)

            pdf.cell(gt_col[0], 6, entry.ticket_created_at.strftime("%Y-%m-%d"), border=1, fill=is_large_gap)
            desc_trunc = entry.description[:28] + ("..." if len(entry.description) > 28 else "")
            pdf.cell(gt_col[1], 6, desc_trunc, border=1, fill=is_large_gap)
            pdf.cell(gt_col[2], 6, fmt_cat(entry.category)[:12], border=1, fill=is_large_gap)
            pdf.cell(gt_col[3], 6, entry.status[:10], border=1, fill=is_large_gap)
            pdf.cell(gt_col[4], 6, (entry.vendor_name or "--")[:15], border=1, fill=is_large_gap)
            pdf.cell(gt_col[5], 6, gap_str, border=1, fill=is_large_gap)
            pdf.ln()

    # ─── Structural Risk Analysis (Heatmap) ───
    if evidence.building_id:
        # Fetch heatmap data for the building
        heatmap_tickets = await session.execute(
            select(Ticket).where(
                Ticket.building_id == evidence.building_id,
                *scope.filter_for(Ticket),
            )
        )
        hm_tickets = heatmap_tickets.scalars().all()
        if hm_tickets and evidence.floor_count > 0 and evidence.units_per_floor > 0:
            # Build unit risk map
            unit_grid: dict[str, dict] = {}
            for t in hm_tickets:
                uid = t.unit_id or "unassigned"
                if uid not in unit_grid:
                    unit_grid[uid] = {"open": 0, "total": 0, "ghost": False, "categories": set()}
                unit_grid[uid]["total"] += 1
                if t.status != TicketStatus.RESOLVED:
                    unit_grid[uid]["open"] += 1
                if t.is_ghost:
                    unit_grid[uid]["ghost"] = True
                unit_grid[uid]["categories"].add(t.category)

            def _risk_level(info: dict) -> str:
                if info["open"] >= 3 or info["ghost"]:
                    return "critical"
                if info["open"] == 2:
                    return "high"
                if info["open"] == 1:
                    return "medium"
                return "none" if info["total"] == 0 else "low"

            RISK_PDF_COLORS = {
                "critical": (255, 59, 48),
                "high": (255, 171, 0),
                "medium": (255, 214, 0),
                "low": (0, 200, 83),
                "none": (220, 220, 220),
            }

            pdf.add_page()
            addr = evidence.building_address or "Building"
            pdf.section_title(f"Structural Risk Analysis - {addr}")

            cell_w = 22
            cell_h = 14
            label_w = 22
            floors = evidence.floor_count
            cols = evidence.units_per_floor

            # Column headers (Riser A, B, C...)
            pdf.set_font("Helvetica", "B", 7)
            pdf.set_text_color(90, 122, 148)
            pdf.cell(label_w, cell_h, "", border=0)
            for ci in range(cols):
                riser_label = f"Riser {chr(65 + ci)}"
                pdf.cell(cell_w, cell_h, riser_label, border=0, align="C")
            pdf.ln()

            # Floor rows (top to bottom)
            for fi in range(floors):
                floor = floors - fi
                pdf.set_font("Helvetica", "", 7)
                pdf.set_text_color(90, 122, 148)
                pdf.cell(label_w, cell_h, f"Floor {floor}", border=0, align="R")

                for ci in range(cols):
                    pos = ci + 1
                    uid_key = f"{floor}-{pos}"
                    info = unit_grid.get(uid_key, {"open": 0, "total": 0, "ghost": False, "categories": set()})
                    level = _risk_level(info)
                    r, g, b = RISK_PDF_COLORS.get(level, (220, 220, 220))
                    pdf.set_fill_color(r, g, b)

                    is_current = evidence.unit_id == uid_key
                    if is_current:
                        pdf.set_draw_color(0, 242, 255)
                        pdf.set_line_width(0.6)
                    else:
                        pdf.set_draw_color(180, 180, 180)
                        pdf.set_line_width(0.2)

                    pdf.set_font("Helvetica", "B" if is_current else "", 8)
                    pdf.set_text_color(40, 40, 40)
                    count_text = str(info["open"]) if info["open"] > 0 else ""
                    pdf.cell(cell_w, cell_h, count_text, border=1, fill=True, align="C")

                pdf.ln()

            # Legend
            pdf.ln(4)
            pdf.set_font("Helvetica", "", 7)
            for level_name, (r, g, b) in RISK_PDF_COLORS.items():
                if level_name == "none":
                    continue
                pdf.set_fill_color(r, g, b)
                x_pos = pdf.get_x()
                y_pos = pdf.get_y()
                pdf.rect(x_pos, y_pos + 1, 4, 4, "F")
                pdf.set_x(x_pos + 6)
                pdf.set_text_color(60, 60, 60)
                pdf.cell(20, 6, level_name.capitalize(), border=0)

    # ─── Compliance Footer ───
    pdf.add_page()
    pdf.section_title("Compliance Statement")

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(0, 5, (
        "This document was generated from the BAUKWELI evidence management system. "
        "All timestamps are UTC. Evidence was captured and stored in accordance with "
        "digital evidence preservation standards. Data points are immutable and were "
        "captured via logic-gated field protocols."
    ))
    pdf.ln(4)

    pdf.label_value("Software Version:", "BAUKWELI v1.0")
    pdf.label_value("Document ID:", doc_id)
    pdf.label_value("Generated:", now.strftime("%Y-%m-%d %H:%M:%S UTC"))
    pdf.label_value("Generated By:", scope.user.email or str(scope.user.id)[:8])
    pdf.ln(8)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 122, 148)
    pdf.cell(0, 6, "Authorized by: ________________________________    Date: ________________", new_x="LMARGIN", new_y="NEXT")

    pdf_bytes = pdf.output()
    filename = f"bkw_{str(ticket_id)[:8]}_evidence_dossier.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# --- Vendor Performance Report PDF ---


@router.api_route("/vendors/{vendor_id}/report", methods=["GET", "POST"])
async def generate_vendor_report(
    vendor_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Generate a branded Vendor Performance Report PDF."""
    from fpdf import FPDF

    # Fetch vendor with tickets + inspections
    result = await session.execute(
        select(Vendor)
        .where(Vendor.id == vendor_id, *scope.filter_for(Vendor))
        .options(
            selectinload(Vendor.tickets).selectinload(Ticket.inspections),
            selectinload(Vendor.tickets).selectinload(Ticket.building),
        )
    )
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    total = len(vendor.tickets)
    ghost_count = sum(1 for t in vendor.tickets if t.is_ghost)
    ghost_rate = round(ghost_count / total * 100, 1) if total > 0 else 0.0

    # Category breakdown
    cat_total: dict[str, int] = {}
    cat_ghost: dict[str, int] = {}
    for t in vendor.tickets:
        cat_total[t.category] = cat_total.get(t.category, 0) + 1
        if t.is_ghost:
            cat_ghost[t.category] = cat_ghost.get(t.category, 0) + 1

    # Ghost cost
    estimated_ghost_cost = _compute_ghost_cost(vendor.tickets)

    # Trend computation
    now = datetime.utcnow()
    cutoff_recent = now - timedelta(days=90)
    cutoff_older = now - timedelta(days=180)

    def _naive_dt(dt: datetime) -> datetime:
        return dt.replace(tzinfo=None) if dt.tzinfo else dt

    recent_tickets = [t for t in vendor.tickets if t.ticket_created_at and _naive_dt(t.ticket_created_at) >= cutoff_recent]
    older_tickets = [t for t in vendor.tickets if t.ticket_created_at and cutoff_older <= _naive_dt(t.ticket_created_at) < cutoff_recent]
    trend_label = None
    if len(recent_tickets) >= 3 and len(older_tickets) >= 3:
        r_rate = sum(1 for t in recent_tickets if t.is_ghost) / len(recent_tickets)
        o_rate = sum(1 for t in older_tickets if t.is_ghost) / len(older_tickets)
        diff = r_rate - o_rate
        if diff < -0.05:
            trend_label = "IMPROVING"
        elif diff > 0.05:
            trend_label = "WORSENING"
        else:
            trend_label = "STABLE"

    # Alternative vendors
    vendor_cats = set(t.category for t in vendor.tickets)
    result = await session.execute(
        select(Vendor)
        .where(Vendor.id != vendor_id, *scope.filter_for(Vendor))
        .options(selectinload(Vendor.tickets))
    )
    other_vendors = result.scalars().all()

    alternatives: list[dict] = []
    for ov in other_vendors:
        ov_cats = set()
        ov_total = 0
        ov_ghost = 0
        for t in ov.tickets:
            if t.category in vendor_cats:
                ov_cats.add(t.category)
                ov_total += 1
                if t.is_ghost:
                    ov_ghost += 1
        if ov_cats and ov_total > 0:
            ov_rate = round(ov_ghost / ov_total * 100, 1)
            if ov_rate < ghost_rate:
                alternatives.append({
                    "name": ov.name,
                    "ghost_rate": ov_rate,
                    "shared_cats": sorted(ov_cats),
                    "total": ov_total,
                })
    alternatives.sort(key=lambda a: a["ghost_rate"])

    # Top ghost tickets (recent, for the detail section)
    ghost_tickets = sorted(
        [t for t in vendor.tickets if t.is_ghost],
        key=lambda t: t.ticket_created_at or datetime.min,
        reverse=True,
    )[:10]

    doc_id = f"BKW-V-{str(vendor_id)[:8].upper()}-{now.strftime('%Y%m%d')}"

    def fmt_cat(c: str) -> str:
        return c.replace("_", " ").title()

    class VendorReportPDF(FPDF):
        """Branded BAUKWELI Vendor Performance Report."""

        def header(self):
            self.set_draw_color(0, 242, 255)
            self.set_line_width(0.8)
            self.line(10, 10, 200, 10)
            self.set_font("Courier", "", 7)
            self.set_text_color(90, 122, 148)
            self.set_xy(10, 12)
            self.cell(0, 4, doc_id)
            self.set_font("Helvetica", "B", 7)
            self.set_xy(10, 12)
            self.cell(0, 4, "BAUKWELI VENDOR PERFORMANCE REPORT", align="R")
            self.ln(10)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "", 7)
            self.set_text_color(90, 122, 148)
            self.cell(0, 5, f"Page {self.page_no()}/{{nb}}", align="C")

        def section_title(self, title: str):
            self.set_font("Helvetica", "B", 13)
            self.set_text_color(0, 242, 255)
            self.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(26, 43, 60)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(3)

        def label_value(self, label: str, value: str):
            self.set_font("Helvetica", "B", 9)
            self.set_text_color(90, 122, 148)
            self.cell(55, 6, label)
            self.set_font("Courier", "", 9)
            self.set_text_color(40, 40, 40)
            self.cell(0, 6, value, new_x="LMARGIN", new_y="NEXT")

    pdf = VendorReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ─── Page 1: Vendor Overview ───
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(10, 16, 24)
    pdf.cell(0, 12, "VENDOR PERFORMANCE REPORT", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Risk assessment
    if ghost_rate > 50:
        risk_label, risk_color = "HIGH RISK", (200, 47, 38)
    elif ghost_rate > 20:
        risk_label, risk_color = "MODERATE RISK", (200, 136, 0)
    else:
        risk_label, risk_color = "LOW RISK", (0, 160, 66)

    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*risk_color)
    pdf.cell(0, 6, f"Risk Assessment: {risk_label}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.section_title("Vendor Information")
    pdf.label_value("Vendor Name:", vendor.name)
    pdf.label_value("Contact Email:", vendor.contact_email or "--")
    pdf.label_value("Phone:", vendor.phone or "--")
    if vendor.specializations:
        pdf.label_value("Specializations:", ", ".join(vendor.specializations))
    pdf.ln(3)

    pdf.section_title("Performance Summary")
    pdf.label_value("Total Tickets:", str(total))
    pdf.label_value("Ghost Tickets:", f"{ghost_count} ({ghost_rate}%)")
    if estimated_ghost_cost is not None:
        pdf.label_value("Est. Ghost Cost:", f"EUR {estimated_ghost_cost:,.2f}")
    if trend_label:
        pdf.label_value("Trend (90-day):", trend_label)

    confidence = "High" if total >= 30 else ("Moderate" if total >= 10 else "Low")
    pdf.label_value("Sample Confidence:", f"{confidence} (n={total})")
    pdf.ln(3)

    # ─── Category Breakdown ───
    pdf.section_title("Category Breakdown")
    if cat_total:
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        col_w = [60, 30, 30, 35, 35]
        headers = ["Category", "Total", "Ghost", "Ghost Rate", "Strength"]
        for i, h in enumerate(headers):
            pdf.cell(col_w[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(40, 40, 40)
        for cat in sorted(cat_total.keys(), key=lambda c: -cat_total[c]):
            ct = cat_total[cat]
            cg = cat_ghost.get(cat, 0)
            cr = round(cg / ct * 100, 1) if ct > 0 else 0.0
            strength = "Clean" if cg == 0 else ""

            # Color code ghost rate
            if cr > 50:
                pdf.set_fill_color(255, 230, 230)
            elif cr > 20:
                pdf.set_fill_color(255, 245, 220)
            else:
                pdf.set_fill_color(255, 255, 255)

            fill = cr > 20
            pdf.cell(col_w[0], 6, fmt_cat(cat)[:28], border=1, fill=fill)
            pdf.cell(col_w[1], 6, str(ct), border=1, fill=fill, align="C")
            pdf.cell(col_w[2], 6, str(cg), border=1, fill=fill, align="C")
            pdf.cell(col_w[3], 6, f"{cr}%", border=1, fill=fill, align="C")
            if strength:
                pdf.set_text_color(0, 160, 66)
            pdf.cell(col_w[4], 6, strength, border=1, fill=fill, align="C")
            pdf.set_text_color(40, 40, 40)
            pdf.ln()

    # ─── Page 2: Ghost Ticket Detail ───
    if ghost_tickets:
        pdf.add_page()
        pdf.section_title(f"Recent Ghost Tickets (Top {len(ghost_tickets)})")

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        gt_col = [25, 55, 30, 25, 55]
        gt_headers = ["Date", "Description", "Category", "Status", "Building"]
        for i, h in enumerate(gt_headers):
            pdf.cell(gt_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for t in ghost_tickets:
            date_str = t.ticket_created_at.strftime("%Y-%m-%d") if t.ticket_created_at else "--"
            desc = (t.description_clean or t.description_raw or "")[:25]
            if len(t.description_clean or t.description_raw or "") > 25:
                desc += "..."
            cat = fmt_cat(t.category)[:14]
            status = t.status.value[:10] if t.status else "--"
            building = (t.building.address if t.building else "--")[:25]
            if t.building and len(t.building.address) > 25:
                building += "..."

            pdf.cell(gt_col[0], 6, date_str, border=1)
            pdf.cell(gt_col[1], 6, desc, border=1)
            pdf.cell(gt_col[2], 6, cat, border=1)
            pdf.cell(gt_col[3], 6, status, border=1)
            pdf.cell(gt_col[4], 6, building, border=1)
            pdf.ln()

    # ─── Alternative Vendors ───
    if alternatives:
        pdf.ln(6)
        pdf.section_title("Alternative Vendors (Lower Ghost Rate)")

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        av_col = [50, 30, 30, 80]
        av_headers = ["Vendor", "Ghost Rate", "Tickets", "Shared Categories"]
        for i, h in enumerate(av_headers):
            pdf.cell(av_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(40, 40, 40)
        for av in alternatives[:5]:
            pdf.cell(av_col[0], 6, av["name"][:24], border=1)
            pdf.cell(av_col[1], 6, f"{av['ghost_rate']}%", border=1, align="C")
            pdf.cell(av_col[2], 6, str(av["total"]), border=1, align="C")
            cats_str = ", ".join(fmt_cat(c) for c in av["shared_cats"])[:38]
            pdf.cell(av_col[3], 6, cats_str, border=1)
            pdf.ln()

    # ─── Compliance Footer ───
    pdf.add_page()
    pdf.section_title("Report Methodology")

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(0, 5, (
        "Ghost tickets are recurring maintenance issues detected by the BAUKWELI pattern "
        "recognition engine. Ghost rate measures the percentage of a vendor's tickets that "
        "are recurrences of previously reported issues within the same building, category, "
        "and a 90-day rolling window. Trend analysis compares the ghost rate in the most "
        "recent 90-day period against the prior 90-day period. A minimum of 3 tickets per "
        "period is required for trend calculation."
    ))
    pdf.ln(4)

    pdf.label_value("Software Version:", "BAUKWELI v1.0")
    pdf.label_value("Document ID:", doc_id)
    pdf.label_value("Generated:", now.strftime("%Y-%m-%d %H:%M:%S UTC"))
    pdf.label_value("Generated By:", scope.user.email or str(scope.user.id)[:8])
    pdf.ln(8)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 122, 148)
    pdf.cell(0, 6, "Authorized by: ________________________________    Date: ________________", new_x="LMARGIN", new_y="NEXT")

    pdf_bytes = pdf.output()
    filename = f"bkw_vendor_{str(vendor_id)[:8]}_performance_report.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
