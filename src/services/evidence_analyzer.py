"""Evidence gap analysis engine for compliance dashboard.

Analyzes per-ticket evidence gaps with category-specific requirements and
criticality weighting. Mirrors mobile shieldConfig logic on the server side.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus


# ---------------------------------------------------------------------------
# Per-category evidence requirements with weights
# ---------------------------------------------------------------------------

# Weights per evidence type (sum to 1.0 within a category)
EVIDENCE_REQUIREMENTS: dict[str, dict[str, float]] = {
    "LEGAL_MOLD": {
        "inspection": 0.25,
        "moisture_reading": 0.30,
        "photos": 0.20,
        "gps_geotag": 0.10,
        "tenant_statement": 0.15,
    },
    "SAFETY_FIRE": {
        "inspection": 0.30,
        "photos": 0.30,
        "gps_geotag": 0.15,
        "tenant_statement": 0.25,
    },
    "MEP_PLUMBING": {
        "inspection": 0.35,
        "moisture_reading": 0.25,
        "photos": 0.25,
        "gps_geotag": 0.15,
    },
    "MEP_HEATING": {
        "inspection": 0.40,
        "photos": 0.30,
        "gps_geotag": 0.15,
        "tenant_statement": 0.15,
    },
    "MEP_ELECTRIC": {
        "inspection": 0.40,
        "photos": 0.30,
        "gps_geotag": 0.15,
        "tenant_statement": 0.15,
    },
    "MEP_ELEVATOR": {
        "inspection": 0.40,
        "photos": 0.30,
        "gps_geotag": 0.15,
        "tenant_statement": 0.15,
    },
    "STRUCTURAL_ROOF": {
        "inspection": 0.30,
        "photos": 0.30,
        "gps_geotag": 0.15,
        "moisture_reading": 0.25,
    },
    "STRUCTURAL_FACADE": {
        "inspection": 0.35,
        "photos": 0.35,
        "gps_geotag": 0.15,
        "tenant_statement": 0.15,
    },
}

# Default for categories not explicitly listed
_DEFAULT_REQUIREMENTS: dict[str, float] = {
    "inspection": 0.50,
    "photos": 0.30,
    "gps_geotag": 0.20,
}

# High-liability categories get higher criticality
_HIGH_LIABILITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}


# ---------------------------------------------------------------------------
# Evidence check helpers (mirrors dashboard.py logic)
# ---------------------------------------------------------------------------

def _check_moisture(insp: Inspection) -> bool:
    meta = insp.metadata_ if hasattr(insp, "metadata_") else (insp.metadata if hasattr(insp, "metadata") else None)
    if not meta or not isinstance(meta, dict):
        return False
    for key in ("moisture_readings", "moisture_scan", "moisture"):
        if key in meta and meta[key]:
            return True
    return False


def _check_photos(insp: Inspection) -> bool:
    return bool(insp.photo_urls) and len(insp.photo_urls) > 0


def _check_gps(insp: Inspection) -> bool:
    return insp.latitude is not None and insp.longitude is not None


def _check_tenant_statement(insp: Inspection) -> bool:
    if not insp.notes:
        return False
    notes_lower = insp.notes.lower()
    return any(kw in notes_lower for kw in ("mieter", "tenant", "bewohner", "aussage", "statement"))


# ---------------------------------------------------------------------------
# Per-ticket gap analysis
# ---------------------------------------------------------------------------

def analyze_ticket_gaps(
    ticket: Ticket,
    inspections: list[Inspection],
    building_address: str | None = None,
) -> dict[str, Any]:
    """Analyze evidence gaps for a single ticket.

    Returns a dict with:
      - ticket_id, building_address, category
      - missing_items: list of missing evidence type names
      - weighted_score: 0-100 (higher = more complete)
      - criticality: "critical" | "high" | "medium" | "low"
      - is_ghost: bool
    """
    requirements = dict(EVIDENCE_REQUIREMENTS.get(ticket.category, _DEFAULT_REQUIREMENTS))

    # For WORK_DONE tickets, add post_fix_verification as required evidence
    if getattr(ticket, "status", None) == TicketStatus.WORK_DONE:
        # Re-weight: shrink existing weights proportionally and add verification
        verification_weight = 0.30
        scale = 1.0 - verification_weight
        requirements = {k: v * scale for k, v in requirements.items()}
        requirements["post_fix_verification"] = verification_weight

    # Check which evidence is present
    has_inspection = len(inspections) > 0
    has_moisture = any(_check_moisture(i) for i in inspections)
    has_photos = any(_check_photos(i) for i in inspections)
    has_gps = any(_check_gps(i) for i in inspections)
    has_tenant = any(_check_tenant_statement(i) for i in inspections)
    has_verification = any(
        getattr(i, "inspection_type", "baseline") == "verification"
        for i in inspections
    )

    evidence_status = {
        "inspection": has_inspection,
        "moisture_reading": has_moisture,
        "photos": has_photos,
        "gps_geotag": has_gps,
        "tenant_statement": has_tenant,
        "post_fix_verification": has_verification,
    }

    # Calculate weighted score and missing items
    weighted_score = 0.0
    missing_items: list[str] = []

    for evidence_type, weight in requirements.items():
        if evidence_status.get(evidence_type, False):
            weighted_score += weight * 100
        else:
            missing_items.append(evidence_type)

    weighted_score = round(weighted_score, 1)

    # Determine criticality
    is_high_liability = ticket.category in _HIGH_LIABILITY_CATEGORIES
    if is_high_liability and weighted_score < 50:
        criticality = "critical"
    elif is_high_liability and weighted_score < 75:
        criticality = "high"
    elif weighted_score < 30:
        criticality = "high"
    elif weighted_score < 60:
        criticality = "medium"
    else:
        criticality = "low"

    # Build evidence_status dict filtered to only required evidence types
    req_evidence_status = {k: evidence_status.get(k, False) for k in requirements}

    return {
        "ticket_id": ticket.id,
        "building_address": building_address,
        "category": ticket.category,
        "missing_items": missing_items,
        "weighted_score": weighted_score,
        "criticality": criticality,
        "is_ghost": bool(ticket.is_ghost),
        "evidence_status": req_evidence_status,
    }


# ---------------------------------------------------------------------------
# Portfolio-level gap analysis
# ---------------------------------------------------------------------------

async def analyze_portfolio_gaps(
    session: AsyncSession,
    org_id: UUID,
    *,
    category: str | None = None,
    criticality: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Analyze evidence gaps across all unresolved tickets in an org.

    Returns a dict with:
      - gaps: list of per-ticket gap dicts
      - total: total number of tickets with gaps
      - critical_count, high_count
      - avg_weighted_score
    """
    # Fetch unresolved tickets with inspections and building
    query = (
        select(Ticket)
        .where(
            Ticket.org_id == org_id,
            Ticket.status != TicketStatus.RESOLVED,
        )
        .options(
            selectinload(Ticket.inspections),
            selectinload(Ticket.building),
        )
    )
    if category:
        query = query.where(Ticket.category == category)

    result = await session.execute(query)
    tickets = result.scalars().all()

    # Analyze all tickets
    all_gaps: list[dict[str, Any]] = []
    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        address = ticket.building.address if ticket.building else None
        gap = analyze_ticket_gaps(ticket, inspections, address)
        # Only include tickets that actually have missing evidence
        if gap["missing_items"]:
            all_gaps.append(gap)

    # Filter by criticality if requested
    if criticality:
        all_gaps = [g for g in all_gaps if g["criticality"] == criticality]

    # Sort by criticality (critical first) then by weighted_score ascending
    crit_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    all_gaps.sort(key=lambda g: (crit_order.get(g["criticality"], 4), g["weighted_score"]))

    total = len(all_gaps)
    critical_count = sum(1 for g in all_gaps if g["criticality"] == "critical")
    high_count = sum(1 for g in all_gaps if g["criticality"] == "high")
    avg_score = round(sum(g["weighted_score"] for g in all_gaps) / max(total, 1), 1)

    # Paginate
    start = (page - 1) * page_size
    end = start + page_size
    page_gaps = all_gaps[start:end]

    return {
        "gaps": page_gaps,
        "total": total,
        "critical_count": critical_count,
        "high_count": high_count,
        "avg_weighted_score": avg_score,
    }


async def compute_weighted_evidence_avg(
    session: AsyncSession,
    org_id: UUID,
) -> dict[str, Any]:
    """Compute portfolio-wide weighted evidence metrics.

    Returns:
      - weighted_evidence_avg: float (0-100)
      - critical_gap_count: int
      - high_liability_gap_count: int (LEGAL_MOLD/SAFETY_FIRE with critical gaps)
      - buildings_below_threshold: int (buildings with avg weighted score < 50%)
    """
    query = (
        select(Ticket)
        .where(
            Ticket.org_id == org_id,
            Ticket.status != TicketStatus.RESOLVED,
        )
        .options(
            selectinload(Ticket.inspections),
            selectinload(Ticket.building),
        )
    )
    result = await session.execute(query)
    tickets = result.scalars().all()

    if not tickets:
        return {
            "weighted_evidence_avg": 100.0,
            "critical_gap_count": 0,
            "high_liability_gap_count": 0,
            "buildings_below_threshold": 0,
        }

    total_score = 0.0
    critical_count = 0
    high_liability_count = 0
    building_scores: dict[Any, list[float]] = {}

    for ticket in tickets:
        inspections = list(ticket.inspections) if ticket.inspections else []
        gap = analyze_ticket_gaps(ticket, inspections)
        total_score += gap["weighted_score"]

        if gap["criticality"] == "critical":
            critical_count += 1
        if gap["criticality"] in ("critical", "high") and ticket.category in _HIGH_LIABILITY_CATEGORIES:
            high_liability_count += 1

        bid = ticket.building_id
        if bid:
            building_scores.setdefault(bid, []).append(gap["weighted_score"])

    avg = round(total_score / len(tickets), 1)
    buildings_below = sum(
        1 for scores in building_scores.values()
        if (sum(scores) / len(scores)) < 50
    )

    return {
        "weighted_evidence_avg": avg,
        "critical_gap_count": critical_count,
        "high_liability_gap_count": high_liability_count,
        "buildings_below_threshold": buildings_below,
    }
