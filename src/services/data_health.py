"""Data health score computation per building.

Measures data completeness across 4 dimensions:
- Metadata (0.25): address, lat/lng, floor_count, units_per_floor
- Master Data (0.30): unit_master coverage, tenant info, address fields
- Evidence (0.25): avg weighted_score on high-liability tickets (last 12 months)
- Operational (0.20): recent inspection, assigned caretaker, active tickets being worked
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.unit_master import UnitMaster
from src.services.evidence_analyzer import analyze_ticket_gaps

# Dimension weights (sum to 1.0)
W_METADATA = 0.25
W_MASTER_DATA = 0.30
W_EVIDENCE = 0.25
W_OPERATIONAL = 0.20

_HIGH_LIABILITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}
_WORKING_STATUSES = {TicketStatus.ASSIGNED, TicketStatus.INSPECTED, TicketStatus.WORK_DONE}


@dataclass
class BuildingHealthResult:
    building_id: UUID
    building_address: str
    erp_id: str
    overall_score: float
    shield_level: str
    metadata_score: float
    master_data_score: float
    evidence_score: float
    operational_score: float
    action_items: list[str] = field(default_factory=list)
    unit_count: int = 0
    units_with_master_data: int = 0


def _shield_level(score: float) -> str:
    if score >= 90:
        return "active"
    if score >= 70:
        return "pending"
    return "inactive"


def _compute_metadata_score(building: Building) -> tuple[float, list[str]]:
    """Score 0-100 based on building metadata completeness."""
    checks = {
        "address": not building.address.startswith("Unknown"),
        "lat_lng": building.latitude is not None and building.longitude is not None,
        "floor_count": building.floor_count is not None and building.floor_count > 0,
        "units_per_floor": building.units_per_floor is not None and building.units_per_floor > 0,
    }
    score = sum(1 for v in checks.values() if v) / len(checks) * 100
    actions = []
    if not checks["address"]:
        actions.append("Missing verified address")
    if not checks["lat_lng"]:
        actions.append("Missing lat/lng coordinates")
    if not checks["floor_count"]:
        actions.append("Missing floor count")
    if not checks["units_per_floor"]:
        actions.append("Missing units per floor")
    return round(score, 1), actions


async def _compute_master_data_score(
    session: AsyncSession,
    building: Building,
    org_id: UUID,
) -> tuple[float, list[str], int, int]:
    """Score 0-100 based on unit_master coverage for this building."""
    result = await session.execute(
        select(
            func.count(UnitMaster.id),
            func.count(UnitMaster.tenant_name),
            func.count(UnitMaster.tenant_email),
            func.count(UnitMaster.street_address),
        ).where(
            UnitMaster.org_id == org_id,
            UnitMaster.building_erp_id == building.erp_id,
        )
    )
    row = result.one()
    total_units = row[0]
    with_tenant_name = row[1]
    with_tenant_email = row[2]
    with_address = row[3]

    if total_units == 0:
        return 0.0, ["No master data records"], 0, 0

    # Expected units based on building geometry
    expected = (building.floor_count or 1) * (building.units_per_floor or 1)
    coverage_ratio = min(total_units / max(expected, 1), 1.0)

    # Tenant info: count units that have name OR email
    with_tenant = with_tenant_name + with_tenant_email - min(with_tenant_name, with_tenant_email)
    tenant_ratio = with_tenant / total_units if total_units > 0 else 0

    address_ratio = with_address / total_units if total_units > 0 else 0

    score = (coverage_ratio * 40 + tenant_ratio * 35 + address_ratio * 25)
    actions = []
    if coverage_ratio < 0.8:
        missing = max(expected - total_units, 0)
        actions.append(f"Only {total_units}/{expected} units have master data ({missing} missing)")
    if tenant_ratio < 0.5:
        no_tenant = total_units - with_tenant
        actions.append(f"No tenant info for {no_tenant} unit(s)")
    if address_ratio < 0.8:
        no_addr = total_units - with_address
        actions.append(f"Missing address for {no_addr} unit(s)")

    return round(score, 1), actions, total_units, with_tenant


async def _compute_evidence_score(
    session: AsyncSession,
    building_id: UUID,
    now: datetime,
) -> tuple[float, list[str]]:
    """Avg weighted_score across high-liability tickets in last 12 months."""
    twelve_months_ago = now - timedelta(days=365)

    from sqlalchemy.orm import selectinload

    result = await session.execute(
        select(Ticket)
        .where(
            Ticket.building_id == building_id,
            Ticket.category.in_(list(_HIGH_LIABILITY_CATEGORIES)),
            Ticket.ticket_created_at >= twelve_months_ago,
        )
        .options(selectinload(Ticket.inspections))
    )
    tickets = result.scalars().all()

    if not tickets:
        # No high-liability tickets = full evidence score (nothing to worry about)
        return 100.0, []

    total_score = 0.0
    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        gap = analyze_ticket_gaps(ticket, inspections)
        total_score += gap["weighted_score"]

    avg = total_score / len(tickets)

    actions = []
    if avg < 70:
        actions.append(f"Evidence gaps on {len(tickets)} high-liability ticket(s) (avg {avg:.0f}%)")

    return round(avg, 1), actions


async def _compute_operational_score(
    session: AsyncSession,
    building_id: UUID,
    org_id: UUID,
    now: datetime,
) -> tuple[float, list[str]]:
    """Score 0-100 based on operational readiness."""
    ninety_days_ago = now - timedelta(days=90)

    # 1. Recent inspection (last 90 days)?
    insp_count = await session.scalar(
        select(func.count()).select_from(
            select(Inspection.id)
            .join(Ticket, Inspection.ticket_id == Ticket.id)
            .where(
                Ticket.building_id == building_id,
                Inspection.created_at >= ninety_days_ago,
            )
            .subquery()
        )
    ) or 0
    has_recent_inspection = insp_count > 0

    # 2. Has assigned caretaker?
    caretaker_count = await session.scalar(
        select(func.count()).select_from(
            select(BuildingAssignment.id)
            .where(BuildingAssignment.building_id == building_id)
            .subquery()
        )
    ) or 0
    has_caretaker = caretaker_count > 0

    # 3. Has active tickets being worked (not just DETECTED)?
    working_count = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id)
            .where(
                Ticket.building_id == building_id,
                Ticket.status.in_([s.value if hasattr(s, 'value') else s for s in _WORKING_STATUSES]),
            )
            .subquery()
        )
    ) or 0
    has_working_tickets = working_count > 0

    checks = {
        "recent_inspection": has_recent_inspection,
        "assigned_caretaker": has_caretaker,
        "active_work": has_working_tickets,
    }
    score = sum(1 for v in checks.values() if v) / len(checks) * 100

    actions = []
    if not has_recent_inspection:
        actions.append("No inspection in the last 90 days")
    if not has_caretaker:
        actions.append("No assigned caretaker")
    if not has_working_tickets:
        actions.append("No tickets currently being worked")

    return round(score, 1), actions


async def compute_building_health(
    session: AsyncSession,
    building: Building,
    org_id: UUID,
    now: datetime | None = None,
) -> BuildingHealthResult:
    """Compute data health score for a single building."""
    if now is None:
        now = datetime.utcnow()
    now = now.replace(tzinfo=None) if now.tzinfo else now

    metadata_score, metadata_actions = _compute_metadata_score(building)
    master_score, master_actions, unit_count, units_with_md = await _compute_master_data_score(
        session, building, org_id
    )
    evidence_score, evidence_actions = await _compute_evidence_score(
        session, building.id, now
    )
    operational_score, operational_actions = await _compute_operational_score(
        session, building.id, org_id, now
    )

    overall = (
        metadata_score * W_METADATA
        + master_score * W_MASTER_DATA
        + evidence_score * W_EVIDENCE
        + operational_score * W_OPERATIONAL
    )
    overall = round(overall, 1)

    all_actions = metadata_actions + master_actions + evidence_actions + operational_actions

    return BuildingHealthResult(
        building_id=building.id,
        building_address=building.address,
        erp_id=building.erp_id,
        overall_score=overall,
        shield_level=_shield_level(overall),
        metadata_score=metadata_score,
        master_data_score=master_score,
        evidence_score=evidence_score,
        operational_score=operational_score,
        action_items=all_actions,
        unit_count=unit_count,
        units_with_master_data=units_with_md,
    )


async def compute_data_health(
    session: AsyncSession,
    org_id: UUID,
    scope_org_id: UUID | None = None,
) -> dict[str, Any]:
    """Compute data health for all buildings in an org.

    Returns a dict matching DataHealthResponse schema.
    """
    effective_org = scope_org_id or org_id

    result = await session.execute(
        select(Building).where(Building.org_id == effective_org)
    )
    buildings = result.scalars().all()

    results: list[BuildingHealthResult] = []
    for building in buildings:
        health = await compute_building_health(session, building, effective_org)
        results.append(health)

    total = len(results)
    active_count = sum(1 for r in results if r.shield_level == "active")
    pending_count = sum(1 for r in results if r.shield_level == "pending")
    inactive_count = sum(1 for r in results if r.shield_level == "inactive")

    portfolio_score = round(
        sum(r.overall_score for r in results) / max(total, 1), 1
    )

    return {
        "portfolio_score": portfolio_score,
        "portfolio_level": _shield_level(portfolio_score),
        "buildings": [
            {
                "building_id": str(r.building_id),
                "building_address": r.building_address,
                "erp_id": r.erp_id,
                "overall_score": r.overall_score,
                "shield_level": r.shield_level,
                "metadata_score": r.metadata_score,
                "master_data_score": r.master_data_score,
                "evidence_score": r.evidence_score,
                "operational_score": r.operational_score,
                "action_items": r.action_items,
                "unit_count": r.unit_count,
                "units_with_master_data": r.units_with_master_data,
            }
            for r in results
        ],
        "total_buildings": total,
        "active_count": active_count,
        "pending_count": pending_count,
        "inactive_count": inactive_count,
    }
