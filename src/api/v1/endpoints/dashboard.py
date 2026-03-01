"""Dashboard API endpoints for management overview."""

import io
import math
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
    BuildingHealthItem,
    CategoryBreakdown,
    DashboardMapResponse,
    DashboardSummaryResponse,
    DataHealthResponse,
    EvidenceReadiness,
    GhostTimelineEntry,
    InspectionEvidence,
    LiabilityCase,
    LiabilityShieldResponse,
    MapBuilding,
    OnboardingStatusResponse,
    RiskCommandCase,
    RiskCommandResponse,
    RiskHeatmapResponse,
    RiskHeatmapUnit,
    RiserSummary,
    RiskTrendPoint,
    RiskTrendResponse,
    SentinelAlert,
    SentinelResponse,
    StatusBreakdown,
    TicketEvidenceResponse,
    VectorSummary,
    VendorAccountability,
    VendorAccountabilityResponse,
    VendorAppealCreateRequest,
    VendorAppealListResponse,
    VendorAppealResponse,
    VendorAppealReviewRequest,
    VendorCategoryBenchmark,
    VendorCategoryBreakdown,
    VendorCreateRequest,
    VendorDeepDiveResponse,
    VendorGhostBuilding,
    VendorGhostUnit,
    AlternativeVendor,
    VendorInfo,
    VendorListResponse,
    VendorResponse,
    VendorStatusResponse,
    VendorStatusUpdateRequest,
    LIABILITY_VECTORS,
    VECTOR_LABELS,
    LIABILITY_THREATS,
    _CATEGORY_TO_VECTOR,
)
from src.api.v1.schemas.organization import VendorGovernanceSettings
from src.api.v1.schemas.compliance import (
    AuditActivityEntry,
    AuditActivityResponse,
    ComplianceGapsResponse,
    ComplianceOverviewResponse,
    EvidenceByCategoryItem,
    EvidenceGapItem,
    VendorGovernanceSummary,
    classify_action,
)
from src.api.v1.schemas.risk import RiskPredictionResponse
from src.api.v1.schemas.warranty import WarrantyRevokeRequest
from src.api.v1.schemas.sla import SlaOverviewResponse
from src.core.auth import AdminUser, AuditorUser, CurrentUser, PMUser, ScopedOrg, is_platform_user, require_tenant_user
from src.core.database import get_async_session
from src.models.audit_log import AuditLog
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.organization import Organization
from src.models.ticket import Ticket, TicketStatus
from src.models.user import User
from src.models.vendor import Vendor
from src.models.vendor_appeal import VendorAppeal

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# --- Vendor Reliability Helpers ---

# High-liability categories get extra weight in reliability scoring
_HIGH_LIABILITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}


def _naive(dt: datetime) -> datetime:
    """Strip timezone info for comparison with utcnow()."""
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def _compute_reliability_index(
    ghost_rate_pct: float,
    total_tickets: int,
    trend: str | None,
    cat_ghost_rates: dict[str, float],
) -> float:
    """Compute a weighted reliability index (0-100).

    Formula:
    - Base: 100 - ghost_rate_pct
    - Confidence weight: log2(total_tickets + 1) / log2(100), capped at 1.0
    - Trend bonus/penalty: improving +5, worsening -10
    - High-liability penalty: if vendor has >20% ghost rate in LEGAL_MOLD or SAFETY_FIRE, apply -10
    """
    base = 100.0 - ghost_rate_pct

    # Confidence: vendors with more tickets get score closer to their true rate
    # With few tickets, pull toward 50 (uncertain)
    confidence = min(math.log2(total_tickets + 1) / math.log2(100), 1.0)
    score = 50 + (base - 50) * confidence

    # Trend adjustment
    if trend == "improving":
        score += 5
    elif trend == "worsening":
        score -= 10

    # High-liability category penalty
    for cat in _HIGH_LIABILITY_CATEGORIES:
        if cat in cat_ghost_rates and cat_ghost_rates[cat] > 20:
            score -= 10
            break  # Only penalize once

    return round(max(0, min(100, score)), 1)


def _compute_health_badge(reliability_index: float) -> str:
    """Map reliability index to health badge."""
    if reliability_index < 40:
        return "CRITICAL"
    if reliability_index < 70:
        return "WARNING"
    return "HEALTHY"


def _compute_category_benchmarks(
    vendor_cat_total: dict[str, int],
    vendor_cat_ghost: dict[str, int],
    global_cat_stats: dict[str, dict[str, int]],
) -> list[VendorCategoryBenchmark]:
    """Compute per-category benchmark comparing vendor to global average."""
    benchmarks = []
    for cat, count in sorted(vendor_cat_total.items(), key=lambda x: -x[1]):
        vendor_ghosts = vendor_cat_ghost.get(cat, 0)
        vendor_rate = round(vendor_ghosts / count * 100, 1) if count > 0 else 0.0

        global_stats = global_cat_stats.get(cat, {"total": 0, "ghost": 0})
        global_total = global_stats["total"]
        global_ghost = global_stats["ghost"]
        global_rate = round(global_ghost / global_total * 100, 1) if global_total > 0 else 0.0

        benchmarks.append(VendorCategoryBenchmark(
            category=cat,
            vendor_ghost_rate_pct=vendor_rate,
            category_avg_ghost_rate_pct=global_rate,
            vendor_ticket_count=count,
            vendor_ghost_count=vendor_ghosts,
        ))
    return benchmarks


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
        work_done=status_counts.get("work_done", 0),
        verified=status_counts.get("verified", 0),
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

    # First pass: compute global category stats across all vendors
    global_cat_stats: dict[str, dict[str, int]] = {}
    for vendor in vendors:
        for t in vendor.tickets:
            if t.category not in global_cat_stats:
                global_cat_stats[t.category] = {"total": 0, "ghost": 0}
            global_cat_stats[t.category]["total"] += 1
            if t.is_ghost:
                global_cat_stats[t.category]["ghost"] += 1

    now = datetime.utcnow()
    cutoff_recent = now - timedelta(days=90)
    cutoff_older = now - timedelta(days=180)

    vendor_stats = []
    for vendor in vendors:
        total = len(vendor.tickets)
        if total == 0:
            continue

        ghost_count = sum(1 for t in vendor.tickets if t.is_ghost)
        ghost_rate = round(ghost_count / total * 100, 1)

        # Category breakdown
        cat_counts: dict[str, int] = {}
        cat_ghost_counts: dict[str, int] = {}
        for t in vendor.tickets:
            cat_counts[t.category] = cat_counts.get(t.category, 0) + 1
            if t.is_ghost:
                cat_ghost_counts[t.category] = cat_ghost_counts.get(t.category, 0) + 1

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

        # Category benchmarks
        category_benchmarks = _compute_category_benchmarks(
            cat_counts, cat_ghost_counts, global_cat_stats
        )

        # Per-category ghost rates for reliability index
        cat_ghost_rates = {
            b.category: b.vendor_ghost_rate_pct for b in category_benchmarks
        }

        # Reliability index
        reliability_index = _compute_reliability_index(
            ghost_rate, total, ghost_rate_trend, cat_ghost_rates
        )
        health_badge = _compute_health_badge(reliability_index)

        vendor_stats.append(
            VendorAccountability(
                vendor_id=vendor.id,
                vendor_name=vendor.name,
                total_tickets=total,
                ghost_count=ghost_count,
                ghost_rate_pct=ghost_rate,
                estimated_ghost_cost=round(ghost_cost, 2) if has_cost_data else None,
                ghost_rate_trend=ghost_rate_trend,
                reliability_index=reliability_index,
                vendor_health_badge=health_badge,
                vendor_status=vendor.vendor_status or "active",
                blocked_categories=vendor.blocked_categories,
                categories=categories,
                category_benchmarks=category_benchmarks,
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


# --- Vendor Status Update ---

_VALID_VENDOR_STATUSES = {"active", "probation", "blocked"}
_STATUS_SEVERITY = {"active": 0, "warning": 1, "probation": 2, "block": 3, "blocked": 3}


@router.patch("/vendors/{vendor_id}/status", response_model=VendorStatusResponse)
async def update_vendor_status(
    vendor_id: UUID,
    request: VendorStatusUpdateRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Update vendor governance status (Admin only)."""
    require_tenant_user(current_user)

    if request.status not in _VALID_VENDOR_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{request.status}'. Must be one of: {', '.join(sorted(_VALID_VENDOR_STATUSES))}",
        )

    result = await session.execute(
        select(Vendor).where(
            Vendor.id == vendor_id, Vendor.org_id == current_user.org_id
        )
    )
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    vendor.vendor_status = request.status
    vendor.status_reason = request.reason
    vendor.status_changed_at = datetime.utcnow()
    vendor.status_changed_by = current_user.id

    if request.status == "blocked":
        vendor.blocked_categories = request.blocked_categories
    elif request.status in ("active", "probation"):
        vendor.blocked_categories = None

    await session.flush()

    # Fire-and-forget email notification
    from src.config import get_settings as _get_settings
    _settings = _get_settings()
    if _settings.smtp_enabled and vendor.contact_email:
        from src.services.email_sender import send_vendor_status_email
        org = current_user.organization
        await send_vendor_status_email(
            vendor_name=vendor.name,
            vendor_email=vendor.contact_email,
            new_status=request.status,
            reason=request.reason,
            org_name=org.name,
            blocked_categories=request.blocked_categories,
        )

    # Fire-and-forget webhook notification
    await _fire_vendor_status_webhook(
        session, current_user, vendor, request.status, request.reason
    )

    return VendorStatusResponse(
        vendor_id=vendor.id,
        vendor_name=vendor.name,
        vendor_status=vendor.vendor_status,
        blocked_categories=vendor.blocked_categories,
        status_reason=vendor.status_reason,
        status_changed_at=vendor.status_changed_at,
        status_changed_by_email=current_user.email,
    )


async def _fire_vendor_status_webhook(session, user, vendor, new_status, reason):
    """Fire webhook for vendor status change if configured."""
    try:
        org = user.organization
        webhooks = (org.settings or {}).get("webhooks", {})
        config = webhooks.get("vendor_status_changed", {})
        if config.get("enabled") and config.get("url"):
            from src.services.webhook_sender import send_webhook
            await send_webhook(
                url=config["url"],
                secret=config.get("secret", ""),
                event="vendor_status_changed",
                payload={
                    "vendor_id": str(vendor.id),
                    "vendor_name": vendor.name,
                    "new_status": new_status,
                    "reason": reason,
                    "org_name": org.name,
                    "changed_by": user.email,
                },
            )
    except Exception:
        pass  # Fire-and-forget


# --- Vendor Sentinel ---

# Governance defaults (same as organization endpoint)
_GOVERNANCE_DEFAULTS = VendorGovernanceSettings().model_dump()


@router.get("/vendor-sentinel", response_model=SentinelResponse)
async def get_vendor_sentinel(
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """On-demand governance sentinel check for all vendors."""
    from src.services.sentinel_scheduler import run_sentinel_check

    effective_org_id = scope.org_id or scope.user.org_id
    alerts = await run_sentinel_check(session, effective_org_id)

    # Load thresholds for context
    org = scope.user.organization
    if effective_org_id != org.id:
        result = await session.execute(
            select(Organization).where(Organization.id == effective_org_id)
        )
        org = result.scalar_one_or_none() or org

    custom_settings = (org.settings or {}).get("vendor_governance", {})
    thresholds = {**_GOVERNANCE_DEFAULTS, **custom_settings}

    return SentinelResponse(alerts=alerts, thresholds=thresholds)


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
    """Vendor deep-dive: recurrence gap, ghost cost, alternative vendors, ghost buildings."""
    from src.utils.unit_parser import parse_unit_position

    result = await session.execute(
        select(Vendor)
        .where(Vendor.id == vendor_id, *scope.filter_for(Vendor))
        .options(
            selectinload(Vendor.tickets).selectinload(Ticket.inspections),
            selectinload(Vendor.tickets).selectinload(Ticket.building),
            selectinload(Vendor.status_changed_by_user),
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
    ghost_tickets_list = [t for t in vendor.tickets if t.is_ghost and t.ghost_related_ids]
    if ghost_tickets_list:
        all_related_ids: set[UUID] = set()
        for gt in ghost_tickets_list:
            if isinstance(gt.ghost_related_ids, list):
                for rid in gt.ghost_related_ids:
                    all_related_ids.add(UUID(str(rid)) if not isinstance(rid, UUID) else rid)

        if all_related_ids:
            result = await session.execute(
                select(Ticket.id, Ticket.ticket_created_at)
                .where(Ticket.id.in_(list(all_related_ids)))
            )
            related_dates = {row.id: row.ticket_created_at for row in result.all()}

            for gt in ghost_tickets_list:
                if isinstance(gt.ghost_related_ids, list):
                    for rid in gt.ghost_related_ids:
                        rid_uuid = UUID(str(rid)) if not isinstance(rid, UUID) else rid
                        if rid_uuid in related_dates:
                            gap = abs((gt.ticket_created_at - related_dates[rid_uuid]).days)
                            gaps.append(gap)

    avg_recurrence_gap_days = round(sum(gaps) / len(gaps), 1) if gaps else None

    # Trend computation for reliability index
    now = datetime.utcnow()
    cutoff_recent = now - timedelta(days=90)
    cutoff_older = now - timedelta(days=180)
    recent_tickets = [t for t in vendor.tickets if t.ticket_created_at and _naive(t.ticket_created_at) >= cutoff_recent]
    older_tickets = [t for t in vendor.tickets if t.ticket_created_at and cutoff_older <= _naive(t.ticket_created_at) < cutoff_recent]
    ghost_rate_trend: str | None = None
    if len(recent_tickets) >= 3 and len(older_tickets) >= 3:
        r_rate = sum(1 for t in recent_tickets if t.is_ghost) / len(recent_tickets)
        o_rate = sum(1 for t in older_tickets if t.is_ghost) / len(older_tickets)
        diff = r_rate - o_rate
        if diff < -0.05:
            ghost_rate_trend = "improving"
        elif diff > 0.05:
            ghost_rate_trend = "worsening"
        else:
            ghost_rate_trend = "stable"

    # Global category stats for benchmarks
    all_vendor_result = await session.execute(
        select(Vendor)
        .where(*scope.filter_for(Vendor))
        .options(selectinload(Vendor.tickets))
    )
    all_vendors = all_vendor_result.scalars().all()
    global_cat_stats: dict[str, dict[str, int]] = {}
    for v in all_vendors:
        for t in v.tickets:
            if t.category not in global_cat_stats:
                global_cat_stats[t.category] = {"total": 0, "ghost": 0}
            global_cat_stats[t.category]["total"] += 1
            if t.is_ghost:
                global_cat_stats[t.category]["ghost"] += 1

    category_benchmarks = _compute_category_benchmarks(cat_total, cat_ghost, global_cat_stats)
    cat_ghost_rates = {b.category: b.vendor_ghost_rate_pct for b in category_benchmarks}
    reliability_index = _compute_reliability_index(ghost_rate, total, ghost_rate_trend, cat_ghost_rates)
    health_badge = _compute_health_badge(reliability_index)

    # --- Ghost Origin Heatmap (1B) ---
    ghost_buildings: list[VendorGhostBuilding] = []
    # Group ghost tickets by building
    building_ghost_map: dict[UUID, list[Ticket]] = defaultdict(list)
    building_all_map: dict[UUID, list[Ticket]] = defaultdict(list)
    for t in vendor.tickets:
        if t.building_id:
            building_all_map[t.building_id].append(t)
            if t.is_ghost:
                building_ghost_map[t.building_id].append(t)

    for bld_id, ghost_tix in building_ghost_map.items():
        # Get building metadata from the first ticket that has it loaded
        bld = None
        for t in building_all_map[bld_id]:
            if t.building:
                bld = t.building
                break
        if not bld or bld.floor_count <= 0 or bld.units_per_floor <= 0:
            continue

        # Parse unit positions for ghost tickets (prefer pre-computed values)
        unit_data: dict[str, dict] = {}
        for t in building_all_map[bld_id]:
            uid = t.unit_id or "unassigned"
            if uid not in unit_data:
                floor = t.floor if t.floor is not None else parse_unit_position(uid, bld.floor_count, bld.units_per_floor)[0]
                pos = t.position if t.position is not None else parse_unit_position(uid, bld.floor_count, bld.units_per_floor)[1]
                unit_data[uid] = {
                    "floor": floor, "position": pos,
                    "ghost_count": 0, "total_count": 0, "categories": set(),
                }
            unit_data[uid]["total_count"] += 1
            if t.is_ghost:
                unit_data[uid]["ghost_count"] += 1
                unit_data[uid]["categories"].add(t.category)

        ghost_units = [
            VendorGhostUnit(
                unit_id=uid,
                floor=info["floor"],
                position=info["position"],
                ghost_count=info["ghost_count"],
                total_count=info["total_count"],
                categories=sorted(info["categories"]),
            )
            for uid, info in unit_data.items()
            if info["ghost_count"] > 0
        ]

        # Riser concentration: >60% of building's ghosts in one riser (position)
        total_ghosts_in_bld = sum(u.ghost_count for u in ghost_units)
        riser_counts: dict[int, int] = defaultdict(int)
        for u in ghost_units:
            riser_counts[u.position] += u.ghost_count
        riser_concentration = any(
            c / total_ghosts_in_bld > 0.6 for c in riser_counts.values()
        ) if total_ghosts_in_bld > 0 else False

        ghost_buildings.append(VendorGhostBuilding(
            building_id=bld.id,
            building_address=bld.address,
            floor_count=bld.floor_count,
            units_per_floor=bld.units_per_floor,
            ghost_units=ghost_units,
            total_ghosts=total_ghosts_in_bld,
            riser_concentration=riser_concentration,
        ))

    ghost_buildings.sort(key=lambda b: b.total_ghosts, reverse=True)

    # --- Alternative vendors with swap savings (1C) ---
    vendor_cats = set(t.category for t in vendor.tickets)
    vendor_building_ids = set(t.building_id for t in vendor.tickets if t.building_id)

    # Compute avg ghost cost for savings estimation
    avg_ghost_cost = 500.0  # default EUR
    if estimated_ghost_cost and ghost_count > 0:
        avg_ghost_cost = estimated_ghost_cost / ghost_count

    # Annualization factor: scale ticket count to 12 months
    ticket_dates = [_naive(t.ticket_created_at) for t in vendor.tickets if t.ticket_created_at]
    if len(ticket_dates) >= 2:
        date_range_days = (max(ticket_dates) - min(ticket_dates)).days
        annualization_factor = 365 / max(date_range_days, 30)
    else:
        annualization_factor = 1.0

    alternatives: list[AlternativeVendor] = []
    for ov in all_vendors:
        if ov.id == vendor_id:
            continue
        ov_cats_in_common: set[str] = set()
        ov_total_in_cats = 0
        ov_ghost_in_cats = 0
        ov_building_ids: set[UUID] = set()
        for t in ov.tickets:
            if t.category in vendor_cats:
                ov_cats_in_common.add(t.category)
                ov_total_in_cats += 1
                if t.is_ghost:
                    ov_ghost_in_cats += 1
                if t.building_id:
                    ov_building_ids.add(t.building_id)

        if ov_cats_in_common and ov_total_in_cats > 0:
            ov_ghost_rate = round(ov_ghost_in_cats / ov_total_in_cats * 100, 1)
            if ov_ghost_rate < ghost_rate:
                # Swap savings: (current_rate - alt_rate) / 100 * annualized_volume * avg_ghost_cost
                rate_diff = (ghost_rate - ov_ghost_rate) / 100.0
                annualized_tickets = total * annualization_factor
                estimated_savings = round(rate_diff * annualized_tickets * avg_ghost_cost, 2)

                shared_buildings = len(vendor_building_ids & ov_building_ids)

                alternatives.append(AlternativeVendor(
                    vendor_id=ov.id,
                    vendor_name=ov.name,
                    ghost_rate_pct=ov_ghost_rate,
                    shared_categories=sorted(ov_cats_in_common),
                    total_tickets_in_categories=ov_total_in_cats,
                    estimated_annual_savings=estimated_savings if estimated_savings > 0 else None,
                    shared_building_count=shared_buildings,
                ))

    alternatives.sort(key=lambda a: a.ghost_rate_pct)

    # Governance status — resolve email via query (relationship may not refresh on cached objects)
    status_by_email: str | None = None
    if vendor.status_changed_by:
        user_result = await session.execute(
            select(User.email).where(User.id == vendor.status_changed_by)
        )
        status_by_email = user_result.scalar_one_or_none()

    return VendorDeepDiveResponse(
        vendor_id=vendor.id,
        vendor_name=vendor.name,
        total_tickets=total,
        ghost_count=ghost_count,
        ghost_rate_pct=ghost_rate,
        estimated_ghost_cost=estimated_ghost_cost,
        avg_recurrence_gap_days=avg_recurrence_gap_days,
        reliability_index=reliability_index,
        vendor_health_badge=health_badge,
        vendor_status=vendor.vendor_status or "active",
        blocked_categories=vendor.blocked_categories,
        status_reason=vendor.status_reason,
        status_changed_at=vendor.status_changed_at,
        status_changed_by_email=status_by_email,
        categories=categories,
        category_benchmarks=category_benchmarks,
        category_strengths=category_strengths,
        ghost_buildings=ghost_buildings if ghost_buildings else None,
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

    # SLA computation — uses shared service
    from src.services.sla import compute_sla_status as _compute_sla

    sla_response_deadline = None
    sla_resolution_deadline = None
    sla_status = None

    if ticket.status.value != "resolved":
        _sla = _compute_sla(ticket.ticket_created_at, ticket.category)
        sla_response_deadline = _sla["response_deadline"]
        sla_resolution_deadline = _sla["resolution_deadline"]
        sla_status = _sla["status"]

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


@router.get("/tickets/{ticket_id}/delta")
async def get_ticket_delta(
    ticket_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Get pre-fix/post-fix delta view for a ticket with verification data."""
    from src.api.v1.schemas.dashboard import DeltaPhase, DeltaResult, DeltaViewResponse

    # Fetch ticket
    result = await session.execute(
        select(Ticket).where(Ticket.id == ticket_id, *scope.filter_for(Ticket))
    )
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Fetch inspections grouped by type
    result = await session.execute(
        select(Inspection)
        .where(Inspection.ticket_id == ticket_id)
        .order_by(Inspection.created_at.asc())
    )
    inspections = result.scalars().all()

    baseline = [i for i in inspections if i.inspection_type == "baseline"]
    verification = [i for i in inspections if i.inspection_type == "verification"]

    from src.services.verification import compute_inspection_delta
    delta = compute_inspection_delta(baseline, verification, ticket.category)

    # Build pre-fix phase
    pre_photos = []
    for i in baseline:
        pre_photos.extend(i.photo_urls or [])
    pre_phase = DeltaPhase(
        moisture_readings=delta["pre_fix"].get("moisture_readings"),
        photo_urls=pre_photos,
        inspector_id=baseline[-1].inspector_id if baseline else None,
        created_at=baseline[-1].created_at if baseline else None,
    )

    # Build post-fix phase
    post_photos = []
    for i in verification:
        post_photos.extend(i.photo_urls or [])
    post_phase = DeltaPhase(
        moisture_readings=delta["post_fix"].get("moisture_readings"),
        photo_urls=post_photos,
        inspector_id=verification[-1].inspector_id if verification else None,
        created_at=verification[-1].created_at if verification else None,
    )

    delta_result = DeltaResult(
        moisture_change_pct=delta["delta"].get("moisture_change_pct"),
        verdict=delta["delta"]["verdict"],
        meets_threshold=delta["delta"]["meets_threshold"],
    )

    return DeltaViewResponse(
        ticket_id=ticket.id,
        category=ticket.category,
        pre_fix=pre_phase,
        post_fix=post_phase,
        delta=delta_result,
    )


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

    # Fallback: platform users can read any org's tickets
    if not ticket and scope.is_cross_org:
        result = await session.execute(
            select(Ticket)
            .where(Ticket.id == ticket_id)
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

    # Generate QR code for deep-link
    try:
        from src.utils.qr_generator import generate_qr_bytes
        qr_bytes = generate_qr_bytes(f"https://app.baukweli.com/ticket/{ticket_id}")
    except Exception:
        qr_bytes = None

    # ─── Page 1: Executive Summary ───
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(10, 16, 24)
    pdf.cell(0, 12, "BAUKWELI LIABILITY SHIELD", new_x="LMARGIN", new_y="NEXT")

    # Embed QR code in header area
    if qr_bytes:
        qr_y = pdf.get_y() - 12
        pdf.image(io.BytesIO(qr_bytes), x=175, y=qr_y, w=22)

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

    # ─── Evidence Integrity (SHA-256 hashes) ───
    all_hashes: dict[str, str] = {}
    for insp in evidence.inspections:
        # Fetch photo_hashes from the inspection model (may not be in schema)
        insp_obj_result = await session.execute(
            select(Inspection).where(Inspection.id == insp.id)
        )
        insp_obj = insp_obj_result.scalar_one_or_none()
        if insp_obj and insp_obj.photo_hashes:
            all_hashes.update(insp_obj.photo_hashes)

    if all_hashes:
        pdf.ln(6)
        pdf.section_title("Evidence Integrity")
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.cell(0, 5, "SHA-256 hashes of photographic evidence:", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for url, sha_hash in all_hashes.items():
            # Extract just the filename from the URL path
            filename = url.rsplit("/", 1)[-1] if "/" in url else url
            pdf.cell(0, 4, f"{filename}: {sha_hash}", new_x="LMARGIN", new_y="NEXT")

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
    """Generate a branded Vendor Performance Report PDF with benchmarking."""
    from fpdf import FPDF

    # Fetch vendor with tickets + inspections + buildings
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

    recent_tickets = [t for t in vendor.tickets if t.ticket_created_at and _naive(t.ticket_created_at) >= cutoff_recent]
    older_tickets = [t for t in vendor.tickets if t.ticket_created_at and cutoff_older <= _naive(t.ticket_created_at) < cutoff_recent]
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

    # Global category stats for benchmarking
    all_vendor_result = await session.execute(
        select(Vendor)
        .where(*scope.filter_for(Vendor))
        .options(selectinload(Vendor.tickets))
    )
    all_vendors = all_vendor_result.scalars().all()
    global_cat_stats: dict[str, dict[str, int]] = {}
    for v in all_vendors:
        for t in v.tickets:
            if t.category not in global_cat_stats:
                global_cat_stats[t.category] = {"total": 0, "ghost": 0}
            global_cat_stats[t.category]["total"] += 1
            if t.is_ghost:
                global_cat_stats[t.category]["ghost"] += 1

    category_benchmarks = _compute_category_benchmarks(cat_total, cat_ghost, global_cat_stats)
    cat_ghost_rates = {b.category: b.vendor_ghost_rate_pct for b in category_benchmarks}
    reliability_index = _compute_reliability_index(ghost_rate, total, trend_label.lower() if trend_label else None, cat_ghost_rates)
    health_badge = _compute_health_badge(reliability_index)

    # Alternative vendors with savings
    vendor_cats = set(t.category for t in vendor.tickets)
    avg_ghost_cost = 500.0
    if estimated_ghost_cost and ghost_count > 0:
        avg_ghost_cost = estimated_ghost_cost / ghost_count
    ticket_dates = [_naive(t.ticket_created_at) for t in vendor.tickets if t.ticket_created_at]
    if len(ticket_dates) >= 2:
        date_range_days = (max(ticket_dates) - min(ticket_dates)).days
        annualization_factor = 365 / max(date_range_days, 30)
    else:
        annualization_factor = 1.0

    alternatives: list[dict] = []
    for ov in all_vendors:
        if ov.id == vendor_id:
            continue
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
                rate_diff = (ghost_rate - ov_rate) / 100.0
                savings = round(rate_diff * total * annualization_factor * avg_ghost_cost, 2)
                alternatives.append({
                    "name": ov.name,
                    "ghost_rate": ov_rate,
                    "shared_cats": sorted(ov_cats),
                    "total": ov_total,
                    "savings": savings if savings > 0 else None,
                })
    alternatives.sort(key=lambda a: a["ghost_rate"])

    # Top ghost tickets with recurrence gap + evidence info
    ghost_tickets = sorted(
        [t for t in vendor.tickets if t.is_ghost],
        key=lambda t: t.ticket_created_at or datetime.min,
        reverse=True,
    )[:10]

    # Compute gap days for ghost tickets
    ghost_gaps: dict[UUID, int | None] = {}
    if ghost_tickets:
        all_related_ids: set[UUID] = set()
        for gt in ghost_tickets:
            if isinstance(gt.ghost_related_ids, list):
                for rid in gt.ghost_related_ids:
                    all_related_ids.add(UUID(str(rid)) if not isinstance(rid, UUID) else rid)
        if all_related_ids:
            rel_result = await session.execute(
                select(Ticket.id, Ticket.ticket_created_at)
                .where(Ticket.id.in_(list(all_related_ids)))
            )
            related_dates = {row.id: row.ticket_created_at for row in rel_result.all()}
            for gt in ghost_tickets:
                min_gap = None
                if isinstance(gt.ghost_related_ids, list):
                    for rid in gt.ghost_related_ids:
                        rid_uuid = UUID(str(rid)) if not isinstance(rid, UUID) else rid
                        if rid_uuid in related_dates:
                            gap = abs((gt.ticket_created_at - related_dates[rid_uuid]).days)
                            if min_gap is None or gap < min_gap:
                                min_gap = gap
                ghost_gaps[gt.id] = min_gap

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

    # Generate QR code for vendor deep-link
    try:
        from src.utils.qr_generator import generate_qr_bytes
        vendor_qr_bytes = generate_qr_bytes(f"https://app.baukweli.com/vendor/{vendor_id}")
    except Exception:
        vendor_qr_bytes = None

    # ─── Page 1: Vendor Overview ───
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(10, 16, 24)
    pdf.cell(0, 12, "VENDOR PERFORMANCE REPORT", new_x="LMARGIN", new_y="NEXT")

    # Embed QR code in header area
    if vendor_qr_bytes:
        qr_y = pdf.get_y() - 12
        pdf.image(io.BytesIO(vendor_qr_bytes), x=175, y=qr_y, w=22)

    pdf.ln(2)

    # Health badge (replacing simple risk assessment)
    badge_colors = {
        "CRITICAL": (200, 47, 38),
        "WARNING": (200, 136, 0),
        "HEALTHY": (0, 160, 66),
    }
    badge_color = badge_colors.get(health_badge, (90, 90, 90))
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*badge_color)
    pdf.cell(0, 6, f"Health Status: {health_badge}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 122, 148)
    pdf.cell(0, 5, f"Reliability Index: {reliability_index}/100", new_x="LMARGIN", new_y="NEXT")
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
    pdf.label_value("Reliability Index:", f"{reliability_index}/100")
    if estimated_ghost_cost is not None:
        pdf.label_value("Est. Ghost Cost:", f"EUR {estimated_ghost_cost:,.2f}")
    if trend_label:
        pdf.label_value("Trend (90-day):", trend_label)
    confidence = "High" if total >= 30 else ("Moderate" if total >= 10 else "Low")
    pdf.label_value("Sample Confidence:", f"{confidence} (n={total})")
    pdf.ln(3)

    # ─── Comparative Benchmarking (new) ───
    pdf.section_title("Comparative Benchmarking")
    if category_benchmarks:
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        bm_col = [50, 30, 30, 30, 25, 25]
        bm_headers = ["Category", "Vendor %", "Avg %", "Delta", "Count", "Ghosts"]
        for i, h in enumerate(bm_headers):
            pdf.cell(bm_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        for bm in category_benchmarks:
            delta = round(bm.vendor_ghost_rate_pct - bm.category_avg_ghost_rate_pct, 1)
            # Color: green if vendor is below avg, red if above
            if delta > 5:
                pdf.set_fill_color(255, 230, 230)
                fill = True
            elif delta < -5:
                pdf.set_fill_color(230, 255, 230)
                fill = True
            else:
                pdf.set_fill_color(255, 255, 255)
                fill = False

            pdf.set_text_color(40, 40, 40)
            pdf.cell(bm_col[0], 6, fmt_cat(bm.category)[:24], border=1, fill=fill)
            pdf.cell(bm_col[1], 6, f"{bm.vendor_ghost_rate_pct}%", border=1, fill=fill, align="C")
            pdf.cell(bm_col[2], 6, f"{bm.category_avg_ghost_rate_pct}%", border=1, fill=fill, align="C")
            delta_str = f"+{delta}%" if delta > 0 else f"{delta}%"
            if delta > 0:
                pdf.set_text_color(200, 47, 38)
            elif delta < 0:
                pdf.set_text_color(0, 160, 66)
            pdf.cell(bm_col[3], 6, delta_str, border=1, fill=fill, align="C")
            pdf.set_text_color(40, 40, 40)
            pdf.cell(bm_col[4], 6, str(bm.vendor_ticket_count), border=1, fill=fill, align="C")
            pdf.cell(bm_col[5], 6, str(bm.vendor_ghost_count), border=1, fill=fill, align="C")
            pdf.ln()
    pdf.ln(3)

    # ─── Ghost Ticket Detail (enhanced with gap + evidence) ───
    if ghost_tickets:
        pdf.add_page()
        pdf.section_title(f"Recent Ghost Tickets (Top {len(ghost_tickets)})")

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        gt_col = [22, 40, 25, 22, 40, 18, 18]
        gt_headers = ["Date", "Description", "Category", "Status", "Building", "Gap(d)", "Evid."]
        for i, h in enumerate(gt_headers):
            pdf.cell(gt_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for t in ghost_tickets:
            date_str = t.ticket_created_at.strftime("%Y-%m-%d") if t.ticket_created_at else "--"
            desc = (t.description_clean or t.description_raw or "")[:18]
            if len(t.description_clean or t.description_raw or "") > 18:
                desc += ".."
            cat = fmt_cat(t.category)[:12]
            status = t.status.value[:10] if t.status else "--"
            building = (t.building.address if t.building else "--")[:18]
            if t.building and len(t.building.address) > 18:
                building += ".."
            gap_str = str(ghost_gaps.get(t.id, "--")) if ghost_gaps.get(t.id) is not None else "--"

            # Evidence: check if ticket has inspections with photos
            has_insp = len(t.inspections) > 0
            has_photo = any(_check_photos(insp) for insp in t.inspections)
            evidence_str = ""
            if has_insp:
                evidence_str += "I"
            if has_photo:
                evidence_str += "P"
            if not evidence_str:
                evidence_str = "--"

            pdf.cell(gt_col[0], 6, date_str, border=1)
            pdf.cell(gt_col[1], 6, desc, border=1)
            pdf.cell(gt_col[2], 6, cat, border=1)
            pdf.cell(gt_col[3], 6, status, border=1)
            pdf.cell(gt_col[4], 6, building, border=1)
            pdf.cell(gt_col[5], 6, gap_str, border=1, align="C")
            pdf.cell(gt_col[6], 6, evidence_str, border=1, align="C")
            pdf.ln()

        # Evidence legend
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(90, 122, 148)
        pdf.cell(0, 5, "Evidence: I = Inspection, P = Photos", new_x="LMARGIN", new_y="NEXT")

    # ─── Alternative Vendors with Savings ───
    if alternatives:
        pdf.ln(6)
        pdf.section_title("Alternative Vendors (Lower Ghost Rate)")

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        av_col = [40, 25, 25, 35, 65]
        av_headers = ["Vendor", "Ghost %", "Tickets", "Est. Savings", "Shared Categories"]
        for i, h in enumerate(av_headers):
            pdf.cell(av_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(40, 40, 40)
        for av in alternatives[:5]:
            pdf.cell(av_col[0], 6, av["name"][:18], border=1)
            pdf.cell(av_col[1], 6, f"{av['ghost_rate']}%", border=1, align="C")
            pdf.cell(av_col[2], 6, str(av["total"]), border=1, align="C")
            savings_str = f"EUR {av['savings']:,.0f}/yr" if av.get("savings") else "--"
            if av.get("savings"):
                pdf.set_text_color(0, 160, 66)
            pdf.cell(av_col[3], 6, savings_str, border=1, align="C")
            pdf.set_text_color(40, 40, 40)
            cats_str = ", ".join(fmt_cat(c) for c in av["shared_cats"])[:30]
            pdf.cell(av_col[4], 6, cats_str, border=1)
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
    pdf.ln(3)
    pdf.multi_cell(0, 5, (
        "The Reliability Index (0-100) is a weighted composite score. Base score is "
        "100 minus ghost rate, weighted by sample confidence (logarithmic scale of ticket "
        "count). Trend direction applies a +5 bonus for improving or -10 penalty for "
        "worsening. High-liability categories (LEGAL_MOLD, SAFETY_FIRE) with >20% ghost "
        "rate apply an additional -10 penalty. Health badges: CRITICAL (<40), WARNING (<70), "
        "HEALTHY (>=70)."
    ))
    pdf.ln(3)
    pdf.multi_cell(0, 5, (
        "Estimated annual savings for alternative vendors are calculated as: "
        "(current_ghost_rate - alt_ghost_rate) / 100 x annualized_ticket_volume x "
        "avg_ghost_cost. Savings are projections based on historical data."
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


# --- Vendor Appeals ---


async def _compute_vendor_leakage(
    session: AsyncSession, vendor_id: UUID, org_id: UUID
) -> tuple[float | None, dict | None]:
    """Compute estimated financial leakage for a vendor based on ghost tickets.

    Returns (estimated_leakage, leakage_details) or (None, None) if no tickets.
    """
    result = await session.execute(
        select(Ticket).where(Ticket.vendor_id == vendor_id, Ticket.org_id == org_id)
    )
    tickets = result.scalars().all()
    if not tickets:
        return None, None

    total = len(tickets)
    ghost_count = sum(1 for t in tickets if t.is_ghost)
    if total == 0:
        return None, None

    ghost_rate = ghost_count / total
    avg_ghost_cost = 350  # Same constant used in vendor deep-dive

    # Annualize: compute ticket date range
    dates = [t.ticket_created_at for t in tickets if t.ticket_created_at]
    if len(dates) >= 2:
        span_days = max((_naive(max(dates)) - _naive(min(dates))).days, 1)
        annual_factor = 365 / span_days
    else:
        annual_factor = 1.0

    estimated_leakage = ghost_count * avg_ghost_cost * annual_factor

    details = {
        "ghost_count": ghost_count,
        "total_tickets": total,
        "ghost_rate_pct": round(ghost_rate * 100, 1),
        "avg_ghost_cost": avg_ghost_cost,
        "annual_factor": round(annual_factor, 2),
    }
    return round(estimated_leakage, 2), details


@router.post("/vendors/{vendor_id}/appeals", response_model=VendorAppealResponse, status_code=201)
async def create_vendor_appeal(
    vendor_id: UUID,
    request: VendorAppealCreateRequest,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create an appeal on behalf of a vendor (PM or Admin)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    result = await session.execute(
        select(Vendor).where(Vendor.id == vendor_id, Vendor.org_id == org_id)
    )
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if vendor.vendor_status not in ("probation", "blocked"):
        raise HTTPException(
            status_code=400,
            detail=f"Appeals can only be filed for vendors on probation or blocked (current: {vendor.vendor_status})",
        )

    appeal = VendorAppeal(
        vendor_id=vendor.id,
        org_id=org_id,
        appeal_reason=request.reason,
        status="pending",
    )
    session.add(appeal)
    await session.flush()

    estimated_leakage, leakage_details = await _compute_vendor_leakage(session, vendor_id, org_id)

    return VendorAppealResponse(
        id=appeal.id,
        vendor_id=appeal.vendor_id,
        appeal_reason=appeal.appeal_reason,
        status=appeal.status,
        reviewer_email=None,
        reviewer_notes=None,
        reviewed_at=None,
        created_at=appeal.created_at,
        estimated_leakage=estimated_leakage,
        leakage_details=leakage_details,
    )


@router.get("/vendors/{vendor_id}/appeals", response_model=VendorAppealListResponse)
async def list_vendor_appeals(
    vendor_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """List appeals for a vendor."""
    result = await session.execute(
        select(VendorAppeal)
        .where(VendorAppeal.vendor_id == vendor_id, *scope.filter_for(VendorAppeal))
        .order_by(VendorAppeal.created_at.desc())
    )
    appeals = result.scalars().all()

    estimated_leakage, leakage_details = await _compute_vendor_leakage(
        session, vendor_id, scope.org_id or scope.user.org_id
    )

    items = []
    for a in appeals:
        reviewer_email = None
        if a.reviewer_id:
            user_result = await session.execute(
                select(User).where(User.id == a.reviewer_id)
            )
            reviewer = user_result.scalar_one_or_none()
            if reviewer:
                reviewer_email = reviewer.email

        items.append(VendorAppealResponse(
            id=a.id,
            vendor_id=a.vendor_id,
            appeal_reason=a.appeal_reason,
            status=a.status,
            reviewer_email=reviewer_email,
            reviewer_notes=a.reviewer_notes,
            reviewed_at=a.reviewed_at,
            created_at=a.created_at,
            estimated_leakage=estimated_leakage,
            leakage_details=leakage_details,
        ))

    return VendorAppealListResponse(appeals=items)


@router.patch("/vendors/appeals/{appeal_id}/review", response_model=VendorAppealResponse)
async def review_vendor_appeal(
    appeal_id: UUID,
    request: VendorAppealReviewRequest,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Review a pending vendor appeal (Admin only)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    result = await session.execute(
        select(VendorAppeal).where(
            VendorAppeal.id == appeal_id, VendorAppeal.org_id == org_id
        )
    )
    appeal = result.scalar_one_or_none()
    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found")

    if appeal.status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Appeal has already been {appeal.status}",
        )

    appeal.status = request.decision
    appeal.reviewer_id = current_user.id
    appeal.reviewer_notes = request.notes
    appeal.reviewed_at = datetime.utcnow()

    # If approved, restore vendor to active
    if request.decision == "approved":
        vendor_result = await session.execute(
            select(Vendor).where(Vendor.id == appeal.vendor_id)
        )
        vendor = vendor_result.scalar_one_or_none()
        if vendor:
            vendor.vendor_status = "active"
            vendor.blocked_categories = None
            vendor.status_reason = f"Appeal approved: {request.notes or 'No notes'}"
            vendor.status_changed_at = datetime.utcnow()
            vendor.status_changed_by = current_user.id

            # Appeal record itself serves as audit trail (AuditLog requires ticket_id)

    await session.flush()

    estimated_leakage, leakage_details = await _compute_vendor_leakage(
        session, appeal.vendor_id, org_id
    )

    return VendorAppealResponse(
        id=appeal.id,
        vendor_id=appeal.vendor_id,
        appeal_reason=appeal.appeal_reason,
        status=appeal.status,
        reviewer_email=current_user.email,
        reviewer_notes=appeal.reviewer_notes,
        reviewed_at=appeal.reviewed_at,
        created_at=appeal.created_at,
        estimated_leakage=estimated_leakage,
        leakage_details=leakage_details,
    )


# ---------------------------------------------------------------------------
# SLA Overview
# ---------------------------------------------------------------------------

@router.get("/sla-overview", response_model=SlaOverviewResponse)
async def get_sla_overview(
    scope: ScopedOrg,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
) -> SlaOverviewResponse:
    """Portfolio-wide SLA compliance overview for unresolved tickets."""
    from src.services.sla import compute_sla_overview

    org = None
    if scope.org_id:
        result = await session.execute(
            select(Organization).where(Organization.id == scope.org_id)
        )
        org = result.scalar_one_or_none()

    data = await compute_sla_overview(session, scope.org_id or current_user.org_id, org)
    return SlaOverviewResponse(**data)


# ---------------------------------------------------------------------------
# Risk Prediction
# ---------------------------------------------------------------------------

@router.get("/risk-prediction", response_model=RiskPredictionResponse)
async def get_risk_prediction(
    scope: ScopedOrg,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
) -> RiskPredictionResponse:
    """Predictive risk scores for all buildings in the org."""
    from src.services.risk_predictor import predict_portfolio_risk

    data = await predict_portfolio_risk(session, scope.org_id or current_user.org_id)
    return RiskPredictionResponse(**data)


# ---------------------------------------------------------------------------
# Compliance / Auditor Dashboard
# ---------------------------------------------------------------------------

@router.get("/compliance-overview", response_model=ComplianceOverviewResponse)
async def get_compliance_overview(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
) -> ComplianceOverviewResponse:
    """Aggregated compliance overview for auditors — evidence, SLA, vendor governance."""
    org_id = scope.org_id or current_user.org_id

    # Total buildings
    total_buildings = await session.scalar(
        select(func.count()).select_from(
            select(Building.id).where(*scope.filter_for(Building)).subquery()
        )
    ) or 0

    # Total tickets
    total_tickets = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id).where(*scope.filter_for(Ticket)).subquery()
        )
    ) or 0

    # Total inspections (via ticket org scope)
    insp_count = await session.scalar(
        select(func.count()).select_from(
            select(Inspection.id)
            .join(Ticket, Inspection.ticket_id == Ticket.id)
            .where(*scope.filter_for(Ticket))
            .subquery()
        )
    ) or 0

    # Evidence completion by category
    categories_result = await session.execute(
        select(Ticket.category, func.count(Ticket.id).label("cnt"))
        .where(*scope.filter_for(Ticket))
        .group_by(Ticket.category)
    )
    cat_totals = {row[0]: row[1] for row in categories_result}

    # Tickets with at least one inspection
    inspected_result = await session.execute(
        select(Ticket.category, func.count(func.distinct(Ticket.id)).label("cnt"))
        .join(Inspection, Inspection.ticket_id == Ticket.id)
        .where(*scope.filter_for(Ticket))
        .group_by(Ticket.category)
    )
    cat_inspected = {row[0]: row[1] for row in inspected_result}

    evidence_items = []
    total_completion = 0.0
    for cat, total in sorted(cat_totals.items()):
        inspected = cat_inspected.get(cat, 0)
        pct = round(inspected / total * 100, 1) if total > 0 else 0.0
        evidence_items.append(EvidenceByCategoryItem(
            category=cat,
            total_tickets=total,
            with_inspection=inspected,
            completion_pct=pct,
        ))
        total_completion += pct

    evidence_avg = round(total_completion / max(len(cat_totals), 1), 1)

    # SLA overview
    from src.services.sla import compute_sla_overview
    sla = await compute_sla_overview(session, org_id)

    # Vendor governance summary
    vendor_result = await session.execute(
        select(Vendor.vendor_status, func.count(Vendor.id))
        .where(*scope.filter_for(Vendor))
        .group_by(Vendor.vendor_status)
    )
    governance = VendorGovernanceSummary()
    for status_val, count in vendor_result:
        s = status_val or "active"
        if s == "active":
            governance.active = count
        elif s == "warning":
            governance.warning = count
        elif s == "probation":
            governance.probation = count
        elif s in ("block", "blocked"):
            governance.blocked += count

    # Weighted evidence metrics
    from src.services.evidence_analyzer import compute_weighted_evidence_avg
    weighted = await compute_weighted_evidence_avg(session, org_id)

    return ComplianceOverviewResponse(
        evidence_completion_avg=evidence_avg,
        evidence_by_category=evidence_items,
        sla_compliance_pct=sla["compliance_pct"],
        sla_by_category=sla["by_category"],
        vendor_governance_summary=governance,
        total_buildings=total_buildings,
        total_tickets=total_tickets,
        total_inspections=insp_count,
        weighted_evidence_avg=weighted["weighted_evidence_avg"],
        critical_gap_count=weighted["critical_gap_count"],
        high_liability_gap_count=weighted["high_liability_gap_count"],
        buildings_below_threshold=weighted["buildings_below_threshold"],
    )


@router.get("/compliance-gaps", response_model=ComplianceGapsResponse)
async def get_compliance_gaps(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
    category: str | None = None,
    criticality: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ComplianceGapsResponse:
    """Per-ticket evidence gaps with weighted scores and criticality levels."""
    from src.services.evidence_analyzer import analyze_portfolio_gaps

    org_id = scope.org_id or current_user.org_id
    data = await analyze_portfolio_gaps(
        session, org_id,
        category=category,
        criticality=criticality,
        page=page,
        page_size=page_size,
    )

    gaps = [EvidenceGapItem(**g) for g in data["gaps"]]
    return ComplianceGapsResponse(
        gaps=gaps,
        total=data["total"],
        critical_count=data["critical_count"],
        high_count=data["high_count"],
        avg_weighted_score=data["avg_weighted_score"],
    )


@router.get("/audit-activity", response_model=AuditActivityResponse)
async def get_audit_activity(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
    page: int = 1,
    page_size: int = 20,
    action_category: str | None = None,
) -> AuditActivityResponse:
    """Paginated portfolio-wide audit log with ticket+building+user context."""
    from sqlalchemy.orm import aliased

    # Build query joining audit_log → ticket → building, and audit_log → user
    query = (
        select(
            AuditLog,
            Ticket.description_clean,
            Building.address,
            User.email,
        )
        .outerjoin(Ticket, AuditLog.ticket_id == Ticket.id)
        .outerjoin(Building, Ticket.building_id == Building.id)
        .outerjoin(User, AuditLog.user_id == User.id)
    )

    # Org scoping — prefer audit_log.org_id if set, fallback to ticket.org_id
    org_filters = scope.filter_for(Ticket)
    if org_filters:
        query = query.where(*org_filters)

    # Filter by action_category if specified
    if action_category:
        from src.api.v1.schemas.compliance import ACTION_CATEGORY_MAP
        matching_actions = [
            action for action, cat in ACTION_CATEGORY_MAP.items()
            if cat == action_category
        ]
        if matching_actions:
            query = query.where(AuditLog.action.in_(matching_actions))

    # Total count
    count_q = select(func.count()).select_from(query.subquery())
    total = await session.scalar(count_q) or 0

    # Paginate
    offset = (page - 1) * page_size
    query = query.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size)
    result = await session.execute(query)
    rows = result.all()

    entries = []
    for audit_log, desc, address, email in rows:
        entries.append(AuditActivityEntry(
            id=audit_log.id,
            ticket_id=audit_log.ticket_id,
            ticket_description=desc,
            building_address=address,
            user_email=email,
            action=audit_log.action,
            action_category=classify_action(audit_log.action),
            details=audit_log.details,
            created_at=audit_log.created_at,
        ))

    return AuditActivityResponse(
        entries=entries,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.api_route("/compliance-report", methods=["GET", "POST"])
async def generate_compliance_report(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Generate a portfolio-level Certified Truth Export PDF."""
    from fpdf import FPDF
    from src.services.evidence_analyzer import (
        EVIDENCE_REQUIREMENTS,
        analyze_portfolio_gaps,
        compute_weighted_evidence_avg,
    )
    from src.services.sla import compute_sla_overview

    org_id = scope.org_id or current_user.org_id
    now = datetime.utcnow()
    doc_id = f"BKW-COMP-{now.strftime('%Y%m%d%H%M')}"

    # Gather data
    weighted = await compute_weighted_evidence_avg(session, org_id)
    sla = await compute_sla_overview(session, org_id)
    gaps_data = await analyze_portfolio_gaps(session, org_id, criticality="critical", page_size=50)

    # Total counts
    total_buildings = await session.scalar(
        select(func.count()).select_from(
            select(Building.id).where(*scope.filter_for(Building)).subquery()
        )
    ) or 0
    total_tickets = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id).where(*scope.filter_for(Ticket)).subquery()
        )
    ) or 0

    # Evidence by category
    cat_result = await session.execute(
        select(Ticket.category, func.count(Ticket.id))
        .where(*scope.filter_for(Ticket))
        .group_by(Ticket.category)
    )
    cat_totals = {row[0]: row[1] for row in cat_result}

    insp_result = await session.execute(
        select(Ticket.category, func.count(func.distinct(Ticket.id)))
        .join(Inspection, Inspection.ticket_id == Ticket.id)
        .where(*scope.filter_for(Ticket))
        .group_by(Ticket.category)
    )
    cat_inspected = {row[0]: row[1] for row in insp_result}

    # Vendor governance
    vendor_result = await session.execute(
        select(Vendor.vendor_status, func.count(Vendor.id))
        .where(*scope.filter_for(Vendor))
        .group_by(Vendor.vendor_status)
    )
    gov_counts = {}
    for status_val, count in vendor_result:
        s = status_val or "active"
        if s in ("block", "blocked"):
            s = "blocked"
        gov_counts[s] = gov_counts.get(s, 0) + count

    # Recent shield events from audit log
    shield_actions = [
        "inspection_created", "photo_uploaded", "moisture_reading",
        "evidence_uploaded", "report_generated",
    ]
    shield_result = await session.execute(
        select(AuditLog, User.email)
        .outerjoin(User, AuditLog.user_id == User.id)
        .outerjoin(Ticket, AuditLog.ticket_id == Ticket.id)
        .where(
            AuditLog.action.in_(shield_actions),
            *scope.filter_for(Ticket),
        )
        .order_by(AuditLog.created_at.desc())
        .limit(20)
    )
    shield_events = shield_result.all()

    # Org name
    org_result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = org_result.scalar_one_or_none()
    org_name = org.name if org else "Unknown"

    def fmt_cat(c: str) -> str:
        return c.replace("_", " ").title()

    class ComplianceReportPDF(FPDF):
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
            self.cell(0, 4, "BAUKWELI COMPLIANCE AUDIT REPORT", align="R")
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

    pdf = ComplianceReportPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ─── Title ───
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(26, 43, 60)
    pdf.cell(0, 12, "COMPLIANCE AUDIT REPORT", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(90, 122, 148)
    pdf.cell(0, 6, org_name, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, now.strftime("%B %d, %Y"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    # ─── Portfolio Summary ───
    pdf.section_title("Portfolio Summary")
    pdf.label_value("Total Buildings:", str(total_buildings))
    pdf.label_value("Total Tickets:", str(total_tickets))
    pdf.label_value("Evidence Avg (simple):", f"{round(sum(cat_inspected.get(c, 0) / max(t, 1) * 100 for c, t in cat_totals.items()) / max(len(cat_totals), 1), 1)}%")
    pdf.label_value("Evidence Avg (weighted):", f"{weighted['weighted_evidence_avg']}%")
    pdf.label_value("SLA Compliance:", f"{sla['compliance_pct']}%")
    pdf.label_value("Critical Evidence Gaps:", str(weighted["critical_gap_count"]))
    pdf.label_value("High-Liability Gaps:", str(weighted["high_liability_gap_count"]))
    pdf.ln(4)

    # ─── Liability Gap Matrix ───
    pdf.section_title("Liability Gap Matrix")
    evidence_types = ["Inspection", "Moisture", "Photos", "GPS", "Tenant Stmt"]
    col_w = [35, 25, 25, 25, 25, 25]
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_text_color(90, 122, 148)
    pdf.set_fill_color(245, 247, 250)
    pdf.cell(col_w[0], 7, "Category", border=1, fill=True)
    for i, et in enumerate(evidence_types):
        pdf.cell(col_w[i + 1], 7, et, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Courier", "", 8)
    for cat in sorted(cat_totals.keys()):
        total_cat = cat_totals[cat]
        inspected = cat_inspected.get(cat, 0)
        pct = round(inspected / total_cat * 100) if total_cat > 0 else 0

        pdf.set_text_color(40, 40, 40)
        pdf.cell(col_w[0], 6, fmt_cat(cat)[:18], border=1)

        # For the matrix cells, show completion check marks
        reqs = EVIDENCE_REQUIREMENTS.get(cat, {"inspection": 1, "photos": 1, "gps_geotag": 1})
        checks = {
            "Inspection": "inspection" in reqs,
            "Moisture": "moisture_reading" in reqs,
            "Photos": "photos" in reqs,
            "GPS": "gps_geotag" in reqs,
            "Tenant Stmt": "tenant_statement" in reqs,
        }
        for i, et in enumerate(evidence_types):
            if not checks[et]:
                pdf.set_text_color(180, 180, 180)
                pdf.cell(col_w[i + 1], 6, "N/A", border=1)
            elif pct >= 75:
                pdf.set_text_color(34, 139, 34)
                pdf.cell(col_w[i + 1], 6, f"{pct}%", border=1)
            elif pct >= 33:
                pdf.set_text_color(200, 150, 0)
                pdf.cell(col_w[i + 1], 6, f"{pct}%", border=1)
            else:
                pdf.set_text_color(200, 50, 50)
                pdf.cell(col_w[i + 1], 6, f"{pct}%", border=1)
        pdf.ln()
    pdf.ln(4)

    # ─── Critical Gaps ───
    if gaps_data["gaps"]:
        pdf.section_title(f"Critical Evidence Gaps ({gaps_data['total']})")
        gap_col = [60, 35, 55, 20]
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        pdf.cell(gap_col[0], 7, "Building", border=1, fill=True)
        pdf.cell(gap_col[1], 7, "Category", border=1, fill=True)
        pdf.cell(gap_col[2], 7, "Missing", border=1, fill=True)
        pdf.cell(gap_col[3], 7, "Score", border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for gap in gaps_data["gaps"][:20]:
            addr = (gap["building_address"] or "Unknown")[:30]
            cat = fmt_cat(gap["category"])[:18]
            missing = ", ".join(gap["missing_items"])[:28]
            score = f"{gap['weighted_score']}%"
            pdf.cell(gap_col[0], 6, addr, border=1)
            pdf.cell(gap_col[1], 6, cat, border=1)
            pdf.cell(gap_col[2], 6, missing, border=1)
            pdf.cell(gap_col[3], 6, score, border=1)
            pdf.ln()
        pdf.ln(4)

    # ─── SLA Compliance ───
    pdf.section_title("SLA Compliance")
    pdf.label_value("Overall:", f"{sla['compliance_pct']}%")
    pdf.label_value("On Track:", str(sla["on_track_count"]))
    pdf.label_value("At Risk:", str(sla["at_risk_count"]))
    pdf.label_value("Breached:", str(sla["breached_count"]))
    pdf.ln(2)

    if sla["by_category"]:
        sla_col = [40, 25, 25, 25, 25]
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        for i, h in enumerate(["Category", "Total", "On Track", "At Risk", "Breached"]):
            pdf.cell(sla_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(40, 40, 40)
        for cat_stat in sla["by_category"]:
            pdf.cell(sla_col[0], 6, fmt_cat(cat_stat["category"])[:20], border=1)
            pdf.cell(sla_col[1], 6, str(cat_stat["total"]), border=1)
            pdf.cell(sla_col[2], 6, str(cat_stat.get("on_track", 0)), border=1)
            pdf.cell(sla_col[3], 6, str(cat_stat.get("at_risk", 0)), border=1)
            pdf.cell(sla_col[4], 6, str(cat_stat.get("breached", 0)), border=1)
            pdf.ln()
    pdf.ln(4)

    # ─── Vendor Governance ───
    pdf.section_title("Vendor Governance")
    for status_name in ["active", "warning", "probation", "blocked"]:
        pdf.label_value(f"{status_name.title()}:", str(gov_counts.get(status_name, 0)))
    pdf.ln(4)

    # ─── Recent Shield Events ───
    if shield_events:
        pdf.section_title(f"Recent Shield Events ({len(shield_events)})")
        se_col = [30, 50, 50, 40]
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.set_fill_color(245, 247, 250)
        for i, h in enumerate(["Date", "Action", "User", "Details"]):
            pdf.cell(se_col[i], 7, h, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(40, 40, 40)
        for log, email in shield_events:
            pdf.cell(se_col[0], 6, log.created_at.strftime("%Y-%m-%d"), border=1)
            pdf.cell(se_col[1], 6, log.action[:25], border=1)
            pdf.cell(se_col[2], 6, (email or "system")[:25], border=1)
            details_str = str(log.details)[:20] if log.details else "--"
            pdf.cell(se_col[3], 6, details_str, border=1)
            pdf.ln()
    pdf.ln(4)

    # ─── Certification Footer ───
    pdf.section_title("Certification")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(0, 5, (
        "This compliance audit report has been generated automatically by the "
        "BAUKWELI platform. All data reflects the current state of the portfolio "
        "at the time of generation."
    ))
    pdf.ln(4)
    pdf.label_value("Document ID:", doc_id)
    pdf.label_value("Generated:", now.strftime("%Y-%m-%d %H:%M:%S UTC"))
    pdf.label_value("Generated By:", current_user.email or str(current_user.id)[:8])

    pdf_bytes = pdf.output()
    filename = f"bkw_compliance_report_{now.strftime('%Y%m%d')}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/compliance-export")
async def export_compliance(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Export compliance overview as CSV."""
    import csv as _csv

    org_id = scope.org_id or current_user.org_id

    from src.services.sla import compute_sla_overview
    sla = await compute_sla_overview(session, org_id)

    output = io.StringIO()
    writer = _csv.writer(output)
    writer.writerow(["metric", "value"])
    writer.writerow(["sla_compliance_pct", sla["compliance_pct"]])
    writer.writerow(["total_tracked", sla["total_tracked"]])
    writer.writerow(["on_track", sla["on_track_count"]])
    writer.writerow(["at_risk", sla["at_risk_count"]])
    writer.writerow(["breached", sla["breached_count"]])

    for cat_stat in sla["by_category"]:
        writer.writerow([
            f"category_{cat_stat['category']}_total",
            cat_stat["total"],
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=compliance_export.csv"},
    )


# ---------------------------------------------------------------------------
# Warranty Certificate endpoints
# ---------------------------------------------------------------------------


@router.get("/buildings/{building_id}/warranty/eligibility")
async def get_warranty_eligibility(
    building_id: UUID,
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Check whether a building qualifies for a warranty certificate."""
    from src.api.v1.schemas.warranty import WarrantyEligibilityResponse
    from src.services.warranty import check_building_eligibility

    org_id = scope.org_id or current_user.org_id
    result = await check_building_eligibility(session, org_id, building_id)

    # Get building address
    building_result = await session.execute(
        select(Building).where(Building.id == building_id)
    )
    building = building_result.scalar_one_or_none()

    return WarrantyEligibilityResponse(
        eligible=result["eligible"],
        checks=result["checks"],
        building_id=building_id,
        building_address=building.address if building else None,
    )


@router.post("/buildings/{building_id}/warranty/issue")
async def issue_warranty_certificate(
    building_id: UUID,
    scope: ScopedOrg,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Manually issue a warranty certificate for an eligible building. Admin only."""
    from src.api.v1.schemas.warranty import WarrantyCertificateResponse
    from src.models.warranty_certificate import CertificateStatus, WarrantyCertificate
    from src.services.warranty import check_building_eligibility, issue_certificate

    org_id = scope.org_id or current_user.org_id

    # Check for existing active certificate
    existing = await session.execute(
        select(WarrantyCertificate).where(
            WarrantyCertificate.building_id == building_id,
            WarrantyCertificate.org_id == org_id,
            WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Building already has an active warranty certificate")

    # Check eligibility
    eligibility = await check_building_eligibility(session, org_id, building_id)
    if not eligibility["eligible"]:
        failed = [c["name"] for c in eligibility["checks"] if not c["passed"]]
        raise HTTPException(400, f"Building not eligible. Failed checks: {', '.join(failed)}")

    cert = await issue_certificate(
        session, org_id, building_id, eligibility["evidence_snapshot"]
    )
    await session.commit()

    return WarrantyCertificateResponse(
        id=cert.id,
        building_id=cert.building_id,
        building_address=cert.building.address if cert.building else None,
        certificate_number=cert.certificate_number,
        status=cert.status,
        issued_at=cert.issued_at,
        expires_at=cert.expires_at,
        evidence_hash=cert.evidence_hash,
        evidence_snapshot=cert.evidence_snapshot,
    )


@router.get("/warranty-certificates")
async def list_warranty_certificates(
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    """List warranty certificates for the org."""
    from src.api.v1.schemas.warranty import WarrantyCertificateResponse, WarrantyListResponse
    from src.models.warranty_certificate import WarrantyCertificate

    org_id = scope.org_id or current_user.org_id

    query = (
        select(WarrantyCertificate)
        .where(WarrantyCertificate.org_id == org_id)
        .options(selectinload(WarrantyCertificate.building))
    )
    if status:
        query = query.where(WarrantyCertificate.status == status)

    # Count
    count_query = select(func.count()).select_from(
        select(WarrantyCertificate.id)
        .where(WarrantyCertificate.org_id == org_id)
        .subquery()
    )
    if status:
        count_query = select(func.count()).select_from(
            select(WarrantyCertificate.id)
            .where(
                WarrantyCertificate.org_id == org_id,
                WarrantyCertificate.status == status,
            )
            .subquery()
        )
    total = await session.scalar(count_query) or 0

    query = query.order_by(WarrantyCertificate.issued_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await session.execute(query)
    certs = result.scalars().all()

    return WarrantyListResponse(
        certificates=[
            WarrantyCertificateResponse(
                id=c.id,
                building_id=c.building_id,
                building_address=c.building.address if c.building else None,
                certificate_number=c.certificate_number,
                status=c.status,
                issued_at=c.issued_at,
                expires_at=c.expires_at,
                evidence_hash=c.evidence_hash,
            )
            for c in certs
        ],
        total=total,
    )


@router.post("/warranty-certificates/{cert_id}/revoke")
async def revoke_warranty_certificate(
    cert_id: UUID,
    body: WarrantyRevokeRequest,
    scope: ScopedOrg,
    current_user: AdminUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Revoke a warranty certificate. Admin only."""
    from src.api.v1.schemas.warranty import WarrantyCertificateResponse, WarrantyRevokeRequest
    from src.services.warranty import revoke_certificate

    cert = await revoke_certificate(session, cert_id, body.reason)
    if not cert:
        raise HTTPException(404, "Certificate not found")

    await session.commit()

    return WarrantyCertificateResponse(
        id=cert.id,
        building_id=cert.building_id,
        building_address=cert.building.address if cert.building else None,
        certificate_number=cert.certificate_number,
        status=cert.status,
        issued_at=cert.issued_at,
        expires_at=cert.expires_at,
        evidence_hash=cert.evidence_hash,
    )


@router.api_route("/buildings/{building_id}/warranty/pdf", methods=["GET", "POST"])
async def generate_warranty_pdf(
    building_id: UUID,
    scope: ScopedOrg,
    current_user: AuditorUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Generate a branded Warranty Certificate PDF for a building."""
    from fpdf import FPDF
    from src.models.warranty_certificate import CertificateStatus, WarrantyCertificate

    org_id = scope.org_id or current_user.org_id
    now = datetime.utcnow()

    # Find the active certificate
    result = await session.execute(
        select(WarrantyCertificate)
        .where(
            WarrantyCertificate.building_id == building_id,
            WarrantyCertificate.org_id == org_id,
            WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
        )
        .options(selectinload(WarrantyCertificate.building))
    )
    cert = result.scalar_one_or_none()
    if not cert:
        raise HTTPException(404, "No active warranty certificate for this building")

    # Org name
    org_result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = org_result.scalar_one_or_none()
    org_name = org.name if org else "Unknown"

    snapshot = cert.evidence_snapshot or {}
    doc_id = cert.certificate_number

    class WarrantyCertificatePDF(FPDF):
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
            self.cell(0, 4, "BAUKWELI COMPLIANCE WARRANTY CERTIFICATE", align="R")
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

        def check_mark(self, passed: bool, label: str):
            if passed:
                self.set_text_color(34, 139, 34)
                mark = "[PASS]"
            else:
                self.set_text_color(200, 50, 50)
                mark = "[FAIL]"
            self.set_font("Courier", "B", 10)
            self.cell(15, 6, mark)
            self.set_font("Helvetica", "", 9)
            self.set_text_color(40, 40, 40)
            self.cell(0, 6, label, new_x="LMARGIN", new_y="NEXT")

    pdf = WarrantyCertificatePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ─── Title ───
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(26, 43, 60)
    pdf.cell(0, 14, "COMPLIANCE WARRANTY", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(0, 242, 255)
    pdf.cell(0, 14, "CERTIFICATE", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ─── Building Info ───
    pdf.section_title("Building Information")
    building = cert.building
    pdf.label_value("Address:", building.address if building else "Unknown")
    pdf.label_value("ERP ID:", building.erp_id if building else "N/A")
    pdf.label_value("Organization:", org_name)
    pdf.label_value("Certificate Number:", doc_id)
    pdf.ln(4)

    # ─── Eligibility Summary ───
    pdf.section_title("Eligibility Verification")
    pdf.check_mark(True, "Evidence Airtight - 100% evidence for all high-liability tickets")
    pdf.check_mark(True, "Ghost-Free - Zero unresolved recurring issue clusters")
    pdf.check_mark(True, "SLA Clean - No SLA breaches in the last 12 months")
    pdf.ln(4)

    # ─── Evidence Snapshot ───
    pdf.section_title("Evidence Snapshot")
    pdf.label_value("Total Tickets:", str(snapshot.get("total_tickets", 0)))
    pdf.label_value("High-Liability Tickets:", str(snapshot.get("high_liability_tickets", 0)))
    pdf.label_value("Total Inspections:", str(snapshot.get("total_inspections", 0)))
    cats = snapshot.get("categories_covered", [])
    pdf.label_value("Categories Covered:", ", ".join(cats) if cats else "N/A")
    pdf.ln(4)

    # ─── Validity ───
    pdf.section_title("Certificate Validity")
    pdf.label_value("Issued:", cert.issued_at.strftime("%B %d, %Y"))
    pdf.label_value("Expires:", cert.expires_at.strftime("%B %d, %Y"))
    pdf.label_value("Status:", cert.status.upper())
    pdf.ln(4)

    # ─── QR Code ───
    qr_data = f"bkw://warranty/{cert.certificate_number}"
    try:
        from src.utils.qr_generator import generate_qr_bytes
        qr_bytes = generate_qr_bytes(qr_data, box_size=4, border=1)
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(qr_bytes)
            tmp_path = tmp.name
        pdf.image(tmp_path, x=80, w=50)
        import os
        os.unlink(tmp_path)
    except Exception:
        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(90, 122, 148)
        pdf.cell(0, 6, f"QR: {qr_data}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ─── Evidence Hash ───
    pdf.section_title("Evidence Integrity")
    pdf.set_font("Courier", "", 8)
    pdf.set_text_color(60, 60, 60)
    pdf.cell(0, 5, f"SHA-256: {cert.evidence_hash}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ─── Footer ───
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(90, 122, 148)
    pdf.multi_cell(0, 5, (
        "This warranty certificate was automatically generated by the BAUKWELI "
        "platform. It certifies that the above building has met all compliance "
        "standards at the time of issuance. The evidence hash can be used to "
        "verify the integrity of the underlying data."
    ))
    pdf.ln(2)
    pdf.label_value("Generated:", now.strftime("%Y-%m-%d %H:%M:%S UTC"))

    pdf_bytes = pdf.output()
    filename = f"bkw_warranty_{cert.certificate_number}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Risk Command Center
# ---------------------------------------------------------------------------


def _unit_to_riser_id(unit_id: str | None, floor_count: int = 5, units_per_floor: int = 4, pre_position: int | None = None) -> str | None:
    """Derive riser letter from unit_id (e.g. '302' → position 2 → 'B')."""
    if not unit_id:
        return None
    if pre_position is not None:
        pos = pre_position
    else:
        from src.utils.unit_parser import parse_unit_position
        _, pos = parse_unit_position(unit_id, floor_count, units_per_floor)
    if pos > 0:
        return chr(ord("A") + pos - 1) if 1 <= pos <= 26 else str(pos)
    return None


# All categories tracked by risk command center
_ALL_RISK_CATEGORIES: set[str] = set()
for _cats in LIABILITY_VECTORS.values():
    _ALL_RISK_CATEGORIES.update(_cats)


@router.get("/risk-command", response_model=RiskCommandResponse)
async def get_risk_command(
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
    vector: str | None = None,
    category: str | None = None,
    criticality: str | None = None,
    strategic_filter: str | None = None,
    building_id: UUID | None = None,
    vendor_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "criticality",
    sort_desc: bool = False,
):
    """Risk Command Center: unified liability view across all high-liability categories."""
    from src.services.evidence_analyzer import analyze_ticket_gaps

    # Determine which categories to include
    target_categories = set(_ALL_RISK_CATEGORIES)
    if vector and vector in LIABILITY_VECTORS:
        target_categories = LIABILITY_VECTORS[vector]
    if category and category in _ALL_RISK_CATEGORIES:
        target_categories = {category}

    # Query unresolved tickets
    stmt = (
        select(Ticket)
        .where(
            Ticket.category.in_(target_categories),
            Ticket.status != TicketStatus.RESOLVED,
            *scope.filter_for(Ticket),
        )
        .options(
            selectinload(Ticket.inspections),
            selectinload(Ticket.building),
            selectinload(Ticket.vendor),
        )
    )
    if building_id:
        stmt = stmt.where(Ticket.building_id == building_id)
    if vendor_id:
        stmt = stmt.where(Ticket.vendor_id == vendor_id)

    result = await session.execute(stmt)
    tickets = result.scalars().all()

    # Analyze each ticket
    all_cases: list[RiskCommandCase] = []
    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        address = ticket.building.address if ticket.building else "Unknown"
        gap = analyze_ticket_gaps(ticket, inspections, address)

        vec_key = _CATEGORY_TO_VECTOR.get(ticket.category, "habitability")
        threat = LIABILITY_THREATS.get(ticket.category, "")
        riser = _unit_to_riser_id(ticket.unit_id, pre_position=ticket.position)

        # Ghost chain length from ghost_related_ids
        ghost_ids = ticket.ghost_related_ids if isinstance(ticket.ghost_related_ids, list) else []
        chain_len = len(ghost_ids) if ghost_ids else (1 if ticket.is_ghost else 0)

        case = RiskCommandCase(
            ticket_id=ticket.id,
            building_id=ticket.building_id,
            building_address=address,
            unit_id=ticket.unit_id,
            description=ticket.description_clean,
            category=ticket.category,
            liability_vector=vec_key,
            liability_threat=threat,
            status=ticket.status.value,
            is_ghost=ticket.is_ghost,
            human_flagged=ticket.human_flagged,
            evidence_status=gap["evidence_status"],
            evidence_completion_pct=gap["weighted_score"],
            criticality=gap["criticality"],
            missing_items=gap["missing_items"],
            riser_id=riser,
            ghost_chain_length=chain_len,
            vendor_name=ticket.vendor.name if ticket.vendor else None,
            ticket_created_at=ticket.ticket_created_at,
        )
        all_cases.append(case)

    # Apply strategic filter
    if strategic_filter == "unshielded":
        all_cases = [c for c in all_cases if c.evidence_completion_pct < 50]
    elif strategic_filter == "ghost_alert":
        all_cases = [c for c in all_cases if c.is_ghost]
    elif strategic_filter == "verified":
        all_cases = [c for c in all_cases if c.evidence_completion_pct == 100]

    # Compute vector summaries from full (filtered) set
    vec_groups: dict[str, list[RiskCommandCase]] = defaultdict(list)
    for c in all_cases:
        vec_groups[c.liability_vector].append(c)

    vectors: list[VectorSummary] = []
    for vec_key_iter, vec_cases in vec_groups.items():
        avg_comp = round(sum(c.evidence_completion_pct for c in vec_cases) / max(len(vec_cases), 1), 1)
        cats = sorted({c.category for c in vec_cases})
        vectors.append(VectorSummary(
            vector=vec_key_iter,
            label=VECTOR_LABELS.get(vec_key_iter, vec_key_iter),
            total_cases=len(vec_cases),
            critical_count=sum(1 for c in vec_cases if c.criticality == "critical"),
            avg_completion=avg_comp,
            categories=cats,
        ))
    vectors.sort(key=lambda v: v.vector)

    total_cases = len(all_cases)
    avg_completion = round(sum(c.evidence_completion_pct for c in all_cases) / max(total_cases, 1), 1)
    critical_gap_count = sum(1 for c in all_cases if c.criticality == "critical")
    global_shield = avg_completion  # portfolio-wide weighted avg

    # Sort
    crit_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    if sort_by == "criticality":
        all_cases.sort(
            key=lambda c: (crit_order.get(c.criticality, 4), c.evidence_completion_pct),
            reverse=sort_desc,
        )
    elif sort_by == "evidence_completion_pct":
        all_cases.sort(key=lambda c: c.evidence_completion_pct, reverse=sort_desc)
    elif sort_by == "building_address":
        all_cases.sort(key=lambda c: c.building_address, reverse=sort_desc)
    elif sort_by == "category":
        all_cases.sort(key=lambda c: c.category, reverse=sort_desc)
    elif sort_by == "ticket_created_at":
        all_cases.sort(key=lambda c: c.ticket_created_at, reverse=sort_desc)

    # Paginate
    total_pages = max(1, math.ceil(total_cases / page_size))
    start = (page - 1) * page_size
    page_cases = all_cases[start : start + page_size]

    return RiskCommandResponse(
        total_cases=total_cases,
        avg_evidence_completion=avg_completion,
        global_shield_score=global_shield,
        critical_gap_count=critical_gap_count,
        vectors=vectors,
        cases=page_cases,
        total_pages=total_pages,
        page=page,
        page_size=page_size,
    )


@router.get("/risk-command/heatmap/{building_id}", response_model=RiskHeatmapResponse)
async def get_risk_command_heatmap(
    building_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Risk Command Center heatmap: per-unit risk with category breakdowns and riser summaries."""
    from src.services.evidence_analyzer import analyze_ticket_gaps
    from src.services.nlp.taxonomy import CATEGORY_PRIORITY, RELATED_CATEGORIES, MaintenanceCategory

    # Fetch building
    result = await session.execute(
        select(Building).where(Building.id == building_id, *scope.filter_for(Building))
    )
    building = result.scalar_one_or_none()
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Fetch all tickets for this building (not just unresolved for full heatmap)
    result = await session.execute(
        select(Ticket)
        .where(Ticket.building_id == building_id, *scope.filter_for(Ticket))
        .options(selectinload(Ticket.inspections))
    )
    tickets = result.scalars().all()

    # Group by unit_id
    unit_tickets: dict[str, list[Ticket]] = defaultdict(list)
    for t in tickets:
        uid = t.unit_id or "BLDG"
        unit_tickets[uid].append(t)

    # Build unit data
    units: list[RiskHeatmapUnit] = []
    riser_data: dict[int, dict] = defaultdict(lambda: {
        "tickets": [], "ghost_count": 0, "total": 0, "categories": set(),
    })

    from src.utils.unit_parser import parse_unit_position

    for uid, utix in unit_tickets.items():
        # Prefer pre-computed floor/position from ticket, fall back to parser
        if uid != "BLDG":
            sample = utix[0]
            floor = sample.floor if sample.floor is not None else parse_unit_position(uid, building.floor_count or 5, building.units_per_floor or 4)[0]
            position = sample.position if sample.position is not None else parse_unit_position(uid, building.floor_count or 5, building.units_per_floor or 4)[1]
        else:
            floor, position = 0, 0

        open_tickets = [t for t in utix if t.status != TicketStatus.RESOLVED]
        categories = sorted({t.category for t in utix})
        has_ghost = any(t.is_ghost for t in utix)

        # Risk level based on open ticket count
        oc = len(open_tickets)
        if oc == 0:
            risk_level = "none"
        elif oc <= 1:
            risk_level = "low"
        elif oc <= 3:
            risk_level = "medium"
        else:
            risk_level = "high"
        if has_ghost and risk_level != "none":
            risk_level = "high"

        # Liability stack score: sum of category priorities for open tickets
        stack_score = sum(
            CATEGORY_PRIORITY.get(MaintenanceCategory(t.category), 0)
            for t in open_tickets
            if t.category in [mc.value for mc in MaintenanceCategory]
        )

        # Category breakdown
        cat_breakdown = []
        for cat in categories:
            cat_tix = [t for t in utix if t.category == cat]
            cat_open = [t for t in cat_tix if t.status != TicketStatus.RESOLVED]
            cat_ghost = any(t.is_ghost for t in cat_tix)
            # Evidence pct for this category in this unit
            epcts = []
            for t in cat_open:
                insps = list(t.inspections) if t.inspections else []
                gap = analyze_ticket_gaps(t, insps)
                epcts.append(gap["weighted_score"])
            avg_epct = round(sum(epcts) / max(len(epcts), 1), 1) if epcts else 0.0
            cat_breakdown.append({
                "category": cat,
                "ticket_count": len(cat_tix),
                "has_ghost": cat_ghost,
                "evidence_pct": avg_epct,
            })

        units.append(RiskHeatmapUnit(
            unit_id=uid,
            floor=floor,
            position=position,
            risk_level=risk_level,
            ticket_count=len(utix),
            open_ticket_count=oc,
            has_ghost=has_ghost,
            categories=categories,
            liability_stack_score=float(stack_score),
            category_breakdown=cat_breakdown,
        ))

        # Aggregate riser data
        if position > 0:
            rd = riser_data[position]
            rd["tickets"].extend(open_tickets)
            rd["ghost_count"] += sum(1 for t in utix if t.is_ghost)
            rd["total"] += len(utix)
            rd["categories"].update(categories)

    # Build riser summaries
    risers: list[RiserSummary] = []
    for pos, rd in sorted(riser_data.items()):
        riser_id = chr(ord("A") + pos - 1) if 1 <= pos <= 26 else str(pos)
        total = rd["total"]
        ghost_count = rd["ghost_count"]
        ghost_rate = round(ghost_count / total * 100, 1) if total > 0 else 0.0

        # Detect causal chains (e.g. STRUCTURAL→MOLD or PLUMBING→MOLD)
        cats = rd["categories"]
        has_causal = False
        for cat_str in cats:
            try:
                mc = MaintenanceCategory(cat_str)
                related = RELATED_CATEGORIES.get(mc, set())
                for other_str in cats:
                    if other_str != cat_str:
                        try:
                            other_mc = MaintenanceCategory(other_str)
                            if other_mc in related:
                                has_causal = True
                                break
                        except ValueError:
                            pass
            except ValueError:
                pass
            if has_causal:
                break

        # Avg risk score from open tickets' category priority
        open_tix = rd["tickets"]
        if open_tix:
            avg_risk = round(
                sum(
                    CATEGORY_PRIORITY.get(MaintenanceCategory(t.category), 0)
                    for t in open_tix
                    if t.category in [mc.value for mc in MaintenanceCategory]
                ) / len(open_tix),
                1,
            )
        else:
            avg_risk = 0.0

        risers.append(RiserSummary(
            riser_id=riser_id,
            position=pos,
            avg_risk_score=avg_risk,
            total_open_tickets=len(open_tix),
            ghost_rate=ghost_rate,
            has_causal_chain=has_causal,
            categories=sorted(cats),
        ))

    # Use actual max floor/position from data so SVG viewport fits all cells
    actual_max_floor = max((u.floor for u in units if u.unit_id != "BLDG"), default=building.floor_count or 5)
    actual_max_pos = max((u.position for u in units if u.unit_id != "BLDG"), default=building.units_per_floor or 4)
    effective_floor_count = max(building.floor_count or 5, actual_max_floor)
    effective_units_per_floor = max(building.units_per_floor or 4, actual_max_pos)

    return RiskHeatmapResponse(
        building_id=building.id,
        address=building.address,
        floor_count=effective_floor_count,
        units_per_floor=effective_units_per_floor,
        units=units,
        risers=risers,
    )


@router.post("/risk-command/correlation-report")
async def generate_correlation_report(
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
    building_id: UUID | None = None,
    vector: str | None = None,
):
    """Generate a Risk Command Center correlation report PDF."""
    from fpdf import FPDF
    from src.services.evidence_analyzer import analyze_ticket_gaps
    from src.services.nlp.taxonomy import CATEGORY_PRIORITY, RELATED_CATEGORIES, MaintenanceCategory

    # Determine categories
    target_categories = set(_ALL_RISK_CATEGORIES)
    if vector and vector in LIABILITY_VECTORS:
        target_categories = LIABILITY_VECTORS[vector]

    # Query tickets
    stmt = (
        select(Ticket)
        .where(
            Ticket.category.in_(target_categories),
            Ticket.status != TicketStatus.RESOLVED,
            *scope.filter_for(Ticket),
        )
        .options(
            selectinload(Ticket.inspections),
            selectinload(Ticket.building),
            selectinload(Ticket.vendor),
        )
    )
    if building_id:
        stmt = stmt.where(Ticket.building_id == building_id)

    result = await session.execute(stmt)
    tickets = result.scalars().all()

    # Analyze gaps
    cases = []
    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        address = ticket.building.address if ticket.building else "Unknown"
        gap = analyze_ticket_gaps(ticket, inspections, address)
        vec_key = _CATEGORY_TO_VECTOR.get(ticket.category, "habitability")
        cases.append({
            "ticket": ticket,
            "gap": gap,
            "vector": vec_key,
            "address": address,
        })

    # Vector summaries
    vec_summaries: dict[str, dict] = {}
    for c in cases:
        vk = c["vector"]
        if vk not in vec_summaries:
            vec_summaries[vk] = {"count": 0, "critical": 0, "total_score": 0.0, "categories": set()}
        vec_summaries[vk]["count"] += 1
        if c["gap"]["criticality"] == "critical":
            vec_summaries[vk]["critical"] += 1
        vec_summaries[vk]["total_score"] += c["gap"]["weighted_score"]
        vec_summaries[vk]["categories"].add(c["gap"]["category"])

    total = len(cases)
    global_score = round(sum(c["gap"]["weighted_score"] for c in cases) / max(total, 1), 1)
    critical_count = sum(1 for c in cases if c["gap"]["criticality"] == "critical")

    # --- Build PDF ---
    now = datetime.utcnow()

    class CorrelationPDF(FPDF):
        def header(self):
            self.set_fill_color(20, 30, 40)
            self.rect(0, 0, 210, 28, "F")
            self.set_font("Helvetica", "B", 14)
            self.set_text_color(255, 255, 255)
            self.set_y(6)
            self.cell(0, 10, "BAUKWELI RISK COMMAND CENTER", new_x="LMARGIN", new_y="NEXT")
            self.set_font("Helvetica", "", 9)
            self.set_text_color(200, 200, 200)
            self.cell(0, 5, f"Correlation Report | {now.strftime('%d %B %Y')}", new_x="LMARGIN", new_y="NEXT")
            self.ln(10)

        def section_title(self, title):
            self.set_font("Helvetica", "B", 11)
            self.set_text_color(20, 30, 40)
            self.set_fill_color(240, 242, 245)
            self.cell(0, 8, f"  {title}", new_x="LMARGIN", new_y="NEXT", fill=True)
            self.ln(2)

        def label_value(self, label, value):
            self.set_font("Helvetica", "B", 9)
            self.set_text_color(60, 60, 60)
            self.cell(55, 5, label, new_x="RIGHT")
            self.set_font("Helvetica", "", 9)
            self.set_text_color(30, 30, 30)
            self.cell(0, 5, str(value), new_x="LMARGIN", new_y="NEXT")

    pdf = CorrelationPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # --- Executive Summary ---
    pdf.section_title("Executive Summary")
    pdf.label_value("Global Shield Score:", f"{global_score}%")
    pdf.label_value("Total Open Cases:", str(total))
    pdf.label_value("Critical Gaps:", str(critical_count))
    pdf.ln(3)

    # Vector breakdown
    pdf.section_title("Vector Breakdown")
    for vk, vs in sorted(vec_summaries.items()):
        avg = round(vs["total_score"] / max(vs["count"], 1), 1)
        label = VECTOR_LABELS.get(vk, vk)
        pdf.label_value(f"{label}:", f"{vs['count']} cases, {vs['critical']} critical, avg {avg}%")
    pdf.ln(3)

    # --- Chain of Liability ---
    pdf.section_title("Chain of Liability")
    # Group by building for causal chain detection
    building_cases: dict[str, list] = defaultdict(list)
    for c in cases:
        addr = c["address"]
        building_cases[addr].append(c)

    for addr, bcases in sorted(building_cases.items(), key=lambda x: -len(x[1]))[:10]:
        cats = {c["gap"]["category"] for c in bcases}
        # Detect causal chains
        chains = []
        for cat_str in cats:
            try:
                mc = MaintenanceCategory(cat_str)
                related = RELATED_CATEGORIES.get(mc, set())
                for other_str in cats:
                    if other_str != cat_str:
                        try:
                            other_mc = MaintenanceCategory(other_str)
                            if other_mc in related:
                                chains.append(f"{cat_str} → {other_str}")
                        except ValueError:
                            pass
            except ValueError:
                pass

        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 5, addr[:60], new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(60, 60, 60)
        if chains:
            pdf.cell(0, 4, f"  Causal chains: {', '.join(set(chains)[:3])}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 4, f"  Open cases: {len(bcases)}, Categories: {', '.join(sorted(cats))}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
    pdf.ln(3)

    # --- Recommendations ---
    pdf.section_title("Recommendations")
    rec_num = 1

    # Riser inspection if causal chains exist
    for addr, bcases in building_cases.items():
        cats = {c["gap"]["category"] for c in bcases}
        if len(cats) > 1:
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(30, 30, 30)
            pdf.cell(0, 5, f"{rec_num}. Schedule riser inspection at {addr[:50]} (multi-category correlation)", new_x="LMARGIN", new_y="NEXT")
            rec_num += 1
            if rec_num > 5:
                break

    # Vendor swap recommendations
    ghost_vendors: dict[str, int] = defaultdict(int)
    total_vendors: dict[str, int] = defaultdict(int)
    for c in cases:
        vname = c["ticket"].vendor.name if c["ticket"].vendor else None
        if vname:
            total_vendors[vname] += 1
            if c["gap"]["is_ghost"]:
                ghost_vendors[vname] += 1

    for vname, gc in sorted(ghost_vendors.items(), key=lambda x: -x[1]):
        tot = total_vendors[vname]
        rate = round(gc / tot * 100, 1) if tot > 0 else 0
        if rate > 30:
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(30, 30, 30)
            pdf.cell(0, 5, f"{rec_num}. Review vendor {vname} (ghost rate: {rate}%)", new_x="LMARGIN", new_y="NEXT")
            rec_num += 1
            if rec_num > 8:
                break

    # Shield enforcement
    low_shield = [c for c in cases if c["gap"]["weighted_score"] < 50]
    if low_shield:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 5, f"{rec_num}. Enforce evidence collection on {len(low_shield)} cases below 50% shield", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(90, 122, 148)
    pdf.multi_cell(0, 5, (
        "This report was automatically generated by the BAUKWELI Risk Command Center. "
        "It analyses cross-category liability correlations and provides algorithmic recommendations "
        "for risk mitigation."
    ))

    pdf_bytes = pdf.output()
    filename = f"bkw_risk_correlation_{now.strftime('%Y%m%d_%H%M')}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Data Health Score
# ---------------------------------------------------------------------------


@router.get("/data-health", response_model=DataHealthResponse)
async def get_data_health(
    scope: ScopedOrg,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
) -> DataHealthResponse:
    """Per-building data health scores with action items."""
    from src.services.data_health import compute_data_health

    data = await compute_data_health(
        session, current_user.org_id, scope.org_id
    )
    return DataHealthResponse(**data)


# ---------------------------------------------------------------------------
# Onboarding Status
# ---------------------------------------------------------------------------


@router.get("/onboarding-status", response_model=OnboardingStatusResponse)
async def get_onboarding_status(
    scope: ScopedOrg,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
) -> OnboardingStatusResponse:
    """Current onboarding progress by checking existing data."""
    from src.models.unit_master import UnitMaster

    org_id = scope.org_id or current_user.org_id

    building_count = await session.scalar(
        select(func.count()).select_from(
            select(Building.id).where(Building.org_id == org_id).subquery()
        )
    ) or 0

    unit_count = await session.scalar(
        select(func.count()).select_from(
            select(UnitMaster.id).where(UnitMaster.org_id == org_id).subquery()
        )
    ) or 0

    tenant_count = await session.scalar(
        select(func.count()).select_from(
            select(UnitMaster.id).where(
                UnitMaster.org_id == org_id,
                (UnitMaster.tenant_name.isnot(None)) | (UnitMaster.tenant_email.isnot(None)),
            ).subquery()
        )
    ) or 0

    inspection_count = await session.scalar(
        select(func.count()).select_from(
            select(Inspection.id)
            .join(Ticket, Inspection.ticket_id == Ticket.id)
            .where(Ticket.org_id == org_id)
            .subquery()
        )
    ) or 0

    # Reuse data_health for aggregate score
    from src.services.data_health import compute_data_health

    health = await compute_data_health(session, org_id)
    portfolio_score = health["portfolio_score"]

    return OnboardingStatusResponse(
        has_buildings=building_count > 0,
        has_master_data=unit_count > 0,
        has_inspections=inspection_count > 0,
        building_count=building_count,
        unit_count=unit_count,
        tenant_count=tenant_count,
        data_health_score=portfolio_score,
    )
