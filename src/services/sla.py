"""SLA tracking and breach detection service."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.organization import Organization
from src.models.ticket import Ticket, TicketStatus

DEFAULT_SLA: dict[str, dict[str, int]] = {
    "LEGAL_MOLD": {"response_hours": 24, "resolution_days": 14},
    "SAFETY_FIRE": {"response_hours": 4, "resolution_days": 7},
    "MEP_ELECTRIC": {"response_hours": 24, "resolution_days": 14},
    "MEP_PLUMBING": {"response_hours": 48, "resolution_days": 21},
    "MEP_HEATING": {"response_hours": 48, "resolution_days": 21},
    "default": {"response_hours": 72, "resolution_days": 30},
}


def get_sla_config(org: Organization | None, category: str) -> dict[str, int]:
    """Return SLA config for a category, merging org overrides with defaults."""
    base = DEFAULT_SLA.get(category, DEFAULT_SLA["default"])

    if org is None:
        return dict(base)

    org_sla = (org.settings or {}).get("sla", {})
    cat_override = org_sla.get(category, {})
    return {**base, **cat_override}


def compute_sla_status(
    ticket_created_at: datetime,
    category: str,
    org: Organization | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute SLA status for a single ticket.

    Returns dict with: status, response_deadline, resolution_deadline,
    remaining_hours (None if breached).
    """
    if now is None:
        now = datetime.utcnow()

    # Strip timezone for comparison
    created = ticket_created_at.replace(tzinfo=None) if ticket_created_at.tzinfo else ticket_created_at
    now = now.replace(tzinfo=None) if now.tzinfo else now

    cfg = get_sla_config(org, category)
    response_deadline = created + timedelta(hours=cfg["response_hours"])
    resolution_deadline = created + timedelta(days=cfg["resolution_days"])

    if now > resolution_deadline:
        sla_status = "breached"
        remaining_hours = None
    elif now > response_deadline:
        sla_status = "at_risk"
        remaining_hours = round((resolution_deadline - now).total_seconds() / 3600, 1)
    else:
        sla_status = "on_track"
        remaining_hours = round((resolution_deadline - now).total_seconds() / 3600, 1)

    return {
        "status": sla_status,
        "response_deadline": response_deadline,
        "resolution_deadline": resolution_deadline,
        "remaining_hours": remaining_hours,
    }


async def find_breached_tickets(
    session: AsyncSession,
    org_id: UUID,
    org: Organization | None = None,
    now: datetime | None = None,
) -> list[Ticket]:
    """Return unresolved tickets that have breached their SLA resolution deadline."""
    if now is None:
        now = datetime.utcnow()

    result = await session.execute(
        select(Ticket).where(
            Ticket.org_id == org_id,
            Ticket.status != TicketStatus.RESOLVED,
        )
    )
    tickets = result.scalars().all()

    breached = []
    for ticket in tickets:
        sla = compute_sla_status(ticket.ticket_created_at, ticket.category, org, now)
        if sla["status"] == "breached":
            breached.append(ticket)
    return breached


async def compute_sla_overview(
    session: AsyncSession,
    org_id: UUID,
    org: Organization | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute portfolio-wide SLA compliance overview."""
    if now is None:
        now = datetime.utcnow()

    result = await session.execute(
        select(Ticket).where(
            Ticket.org_id == org_id,
            Ticket.status != TicketStatus.RESOLVED,
        )
    )
    tickets = result.scalars().all()

    total = len(tickets)
    on_track = 0
    at_risk = 0
    breached = 0
    by_category: dict[str, dict[str, int]] = {}

    for ticket in tickets:
        sla = compute_sla_status(ticket.ticket_created_at, ticket.category, org, now)
        cat = ticket.category or "UNKNOWN"

        if cat not in by_category:
            by_category[cat] = {"total": 0, "on_track": 0, "at_risk": 0, "breached": 0}
        by_category[cat]["total"] += 1

        if sla["status"] == "on_track":
            on_track += 1
            by_category[cat]["on_track"] += 1
        elif sla["status"] == "at_risk":
            at_risk += 1
            by_category[cat]["at_risk"] += 1
        else:
            breached += 1
            by_category[cat]["breached"] += 1

    compliance_pct = round(on_track / total * 100, 1) if total > 0 else 100.0

    return {
        "compliance_pct": compliance_pct,
        "total_tracked": total,
        "on_track_count": on_track,
        "at_risk_count": at_risk,
        "breached_count": breached,
        "by_category": [
            {"category": cat, **counts}
            for cat, counts in sorted(by_category.items())
        ],
    }
