"""Predictive risk scoring service — trend-based risk prediction per building."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus

_HIGH_SEVERITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}
_EVIDENCE_THRESHOLD = 80  # weighted_score below this counts as evidence gap


def _compute_trajectory(recent_avg: float, prior_avg: float) -> str:
    """Compare recent 3-month avg to prior 3-month avg."""
    if prior_avg == 0 and recent_avg == 0:
        return "stable"
    if prior_avg == 0:
        return "rising"
    ratio = recent_avg / prior_avg
    if ratio > 1.15:
        return "rising"
    elif ratio < 0.85:
        return "declining"
    return "stable"


async def _compute_evidence_gap_score(
    session: AsyncSession,
    building_id: UUID,
    now: datetime,
) -> float:
    """Compute evidence gap score for high-liability tickets in a building.

    Returns a value in [0, 1.0] where 1.0 = all high-liability tickets have
    evidence gaps (weighted_score < _EVIDENCE_THRESHOLD).
    """
    from src.services.evidence_analyzer import analyze_ticket_gaps

    twelve_months_ago = now - timedelta(days=365)

    result = await session.execute(
        select(Ticket)
        .where(
            Ticket.building_id == building_id,
            Ticket.category.in_(list(_HIGH_SEVERITY_CATEGORIES)),
            Ticket.ticket_created_at >= twelve_months_ago,
        )
        .options(selectinload(Ticket.inspections))
    )
    tickets = result.scalars().all()

    if not tickets:
        return 0.0

    count_below = 0
    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        gap = analyze_ticket_gaps(ticket, inspections)
        if gap["weighted_score"] < _EVIDENCE_THRESHOLD:
            count_below += 1

    return min(count_below / max(len(tickets), 1), 1.0)


def _compute_riser_contamination_score(
    tickets: list[Ticket],
    floor_count: int,
    units_per_floor: int,
    now: datetime,
) -> float:
    """Compute riser contamination score from ticket list.

    Synchronous — operates on already-fetched tickets.
    Returns a value in [0, 1.0] where 1.0 = all risers with resolved tickets
    also have active tickets (contaminated).
    """
    from src.utils.unit_parser import parse_unit_position

    ninety_days_ago = now - timedelta(days=90)

    active_risers: set[int] = set()
    resolved_risers: set[int] = set()

    for ticket in tickets:
        if not ticket.unit_id:
            continue
        _floor, position = parse_unit_position(ticket.unit_id, floor_count, units_per_floor)
        if position == 0:
            continue

        if ticket.status != TicketStatus.RESOLVED:
            active_risers.add(position)
        elif ticket.ticket_created_at and ticket.ticket_created_at.replace(tzinfo=None) >= ninety_days_ago:
            resolved_risers.add(position)

    contaminated = active_risers & resolved_risers
    total = active_risers | resolved_risers

    if not total:
        return 0.0

    return min(len(contaminated) / max(len(total), 1), 1.0)


async def predict_building_risk(
    session: AsyncSession,
    building_id: UUID,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute predicted risk for a single building."""
    if now is None:
        now = datetime.utcnow()
    now = now.replace(tzinfo=None) if now.tzinfo else now

    # Fetch building for floor/unit data
    building_result = await session.execute(
        select(Building).where(Building.id == building_id)
    )
    building = building_result.scalar_one_or_none()
    floor_count = building.floor_count if building else 5
    units_per_floor = building.units_per_floor if building else 4

    # Fetch tickets for last 6 months
    six_months_ago = now - timedelta(days=180)
    three_months_ago = now - timedelta(days=90)

    result = await session.execute(
        select(Ticket).where(
            Ticket.building_id == building_id,
            Ticket.ticket_created_at >= six_months_ago,
        )
    )
    tickets = result.scalars().all()

    if not tickets:
        return {
            "current_risk": 0.0,
            "predicted_risk": 0.0,
            "trajectory": "stable",
            "confidence": 0.0,
            "contributing_factors": [],
            "factor_breakdown": {
                "frequency": 0.0,
                "ghost_rate": 0.0,
                "severity": 0.0,
                "evidence_gap": 0.0,
                "riser_contamination": 0.0,
                "recency": 0.0,
            },
        }

    total = len(tickets)

    # 1. Ticket frequency — weighted moving avg (weight: 0.25)
    recent_tickets = [t for t in tickets if t.ticket_created_at.replace(tzinfo=None) >= three_months_ago]
    prior_tickets = [t for t in tickets if t.ticket_created_at.replace(tzinfo=None) < three_months_ago]

    recent_count = len(recent_tickets)
    prior_count = len(prior_tickets)

    # Weighted: recent 3 months 2x, normalized to 10 (realistic per-building threshold)
    freq_score = min((recent_count * 2 + prior_count) / 10.0, 1.0)

    # 2. Ghost rate (last 90 days) (weight: 0.20)
    ghost_count = sum(1 for t in recent_tickets if t.is_ghost)
    ghost_rate = ghost_count / max(len(recent_tickets), 1)

    # 3. Category severity (weight: 0.20)
    severity_score = 0.0
    for t in recent_tickets:
        if t.category in _HIGH_SEVERITY_CATEGORIES:
            severity_score += 1.5
        else:
            severity_score += 1.0
    severity_score = min(severity_score / max(len(recent_tickets), 1) / 1.5, 1.0)

    # 4. Evidence gap (weight: 0.15)
    evidence_gap_score = await _compute_evidence_gap_score(session, building_id, now)

    # 5. Riser contamination (weight: 0.10)
    riser_contamination_score = _compute_riser_contamination_score(
        tickets, floor_count, units_per_floor, now
    )

    # 6. Inspection recency (weight: 0.10)
    insp_result = await session.execute(
        select(Inspection).where(
            Inspection.ticket_id.in_([t.id for t in tickets])
        ).order_by(Inspection.created_at.desc()).limit(1)
    )
    last_inspection = insp_result.scalar_one_or_none()

    if last_inspection:
        days_since = (now - last_inspection.created_at.replace(tzinfo=None)).days
        recency_score = min(days_since / 90.0, 1.0)
    else:
        recency_score = 1.0  # No inspection = high risk

    # Combine: 6-factor weighted formula (sum = 1.0)
    predicted_risk = round(
        freq_score * 0.25
        + ghost_rate * 0.20
        + severity_score * 0.20
        + evidence_gap_score * 0.15
        + riser_contamination_score * 0.10
        + recency_score * 0.10,
        3,
    )

    # Severity floor: buildings with active high-severity tickets (LEGAL_MOLD,
    # SAFETY_FIRE) that haven't been resolved must not score below 0.5.
    active_high_severity = any(
        t.category in _HIGH_SEVERITY_CATEGORIES and t.status != TicketStatus.RESOLVED
        for t in recent_tickets
    )
    if active_high_severity:
        predicted_risk = max(predicted_risk, 0.5)

    # Current risk (simpler — just based on recent raw count and ghost rate)
    current_risk = round(
        min(recent_count / 10.0, 1.0) * 0.6 + ghost_rate * 0.4,
        3,
    )

    # Trajectory
    recent_avg = recent_count / 3.0  # per-month avg
    prior_avg = prior_count / 3.0
    trajectory = _compute_trajectory(recent_avg, prior_avg)

    # Contributing factors
    factors = []
    if freq_score > 0.5:
        factors.append("high_ticket_frequency")
    if ghost_rate > 0.3:
        factors.append("high_ghost_rate")
    if severity_score > 0.7:
        factors.append("high_severity_categories")
    if evidence_gap_score > 0.3:
        factors.append("evidence_gaps")
    if riser_contamination_score > 0.3:
        factors.append("riser_contamination")
    if recency_score > 0.7:
        factors.append("overdue_inspection")

    # Confidence based on data volume
    confidence = min(total / 10.0, 1.0)

    return {
        "current_risk": current_risk,
        "predicted_risk": predicted_risk,
        "trajectory": trajectory,
        "confidence": round(confidence, 2),
        "contributing_factors": factors,
        "factor_breakdown": {
            "frequency": round(freq_score, 3),
            "ghost_rate": round(ghost_rate, 3),
            "severity": round(severity_score, 3),
            "evidence_gap": round(evidence_gap_score, 3),
            "riser_contamination": round(riser_contamination_score, 3),
            "recency": round(recency_score, 3),
        },
    }


async def refresh_building_risk(
    session: AsyncSession,
    building_id: UUID,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Predict risk for a building and persist the score to Building.risk_score.

    Does not commit — caller controls the transaction.
    """
    prediction = await predict_building_risk(session, building_id, now)

    result = await session.execute(
        select(Building).where(Building.id == building_id)
    )
    building = result.scalar_one_or_none()
    if building:
        building.risk_score = round(prediction["predicted_risk"] * 100, 1)
        await session.flush()

    return prediction


async def refresh_org_building_risks(
    session: AsyncSession,
    org_id: UUID,
    now: datetime | None = None,
) -> int:
    """Refresh risk scores for all buildings in an organization.

    Returns the count of buildings refreshed.
    """
    result = await session.execute(
        select(Building.id).where(Building.org_id == org_id)
    )
    building_ids = [row[0] for row in result.all()]

    for bid in building_ids:
        await refresh_building_risk(session, bid, now)

    return len(building_ids)


async def predict_portfolio_risk(
    session: AsyncSession,
    org_id: UUID,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute predicted risk for all buildings in an org."""
    result = await session.execute(
        select(Building).where(Building.org_id == org_id)
    )
    buildings = result.scalars().all()

    predictions = []
    total_predicted = 0.0
    rising = 0
    declining = 0

    for building in buildings:
        risk = await predict_building_risk(session, building.id, now)
        predictions.append({
            "building_id": building.id,
            "address": building.address,
            "erp_id": building.erp_id,
            **risk,
        })
        total_predicted += risk["predicted_risk"]
        if risk["trajectory"] == "rising":
            rising += 1
        elif risk["trajectory"] == "declining":
            declining += 1

    predictions.sort(key=lambda p: p["predicted_risk"], reverse=True)

    avg = round(total_predicted / max(len(buildings), 1), 3)

    return {
        "buildings": predictions,
        "portfolio_avg_predicted_risk": avg,
        "buildings_rising": rising,
        "buildings_declining": declining,
    }
