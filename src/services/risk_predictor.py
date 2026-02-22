"""Predictive risk scoring service — trend-based risk prediction per building."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus

_HIGH_SEVERITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}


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


async def predict_building_risk(
    session: AsyncSession,
    building_id: UUID,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute predicted risk for a single building."""
    if now is None:
        now = datetime.utcnow()
    now = now.replace(tzinfo=None) if now.tzinfo else now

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
        }

    total = len(tickets)

    # 1. Ticket frequency — weighted moving avg
    recent_tickets = [t for t in tickets if t.ticket_created_at.replace(tzinfo=None) >= three_months_ago]
    prior_tickets = [t for t in tickets if t.ticket_created_at.replace(tzinfo=None) < three_months_ago]

    recent_count = len(recent_tickets)
    prior_count = len(prior_tickets)

    # Weighted: recent 3 months 2x
    freq_score = min((recent_count * 2 + prior_count) / 30.0, 1.0)

    # 2. Ghost rate (last 90 days)
    ghost_count = sum(1 for t in recent_tickets if t.is_ghost)
    ghost_rate = ghost_count / max(len(recent_tickets), 1)

    # 3. Category severity
    severity_score = 0.0
    for t in recent_tickets:
        if t.category in _HIGH_SEVERITY_CATEGORIES:
            severity_score += 1.5
        else:
            severity_score += 1.0
    severity_score = min(severity_score / max(len(recent_tickets), 1) / 1.5, 1.0)

    # 4. Inspection recency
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

    # 5. Combine: freq*0.35 + ghost*0.25 + severity*0.25 + recency*0.15
    predicted_risk = round(
        freq_score * 0.35
        + ghost_rate * 0.25
        + severity_score * 0.25
        + recency_score * 0.15,
        3,
    )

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
    }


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
