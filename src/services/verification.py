"""Verification service for Truth Handover lifecycle.

Handles delta computation between baseline and verification inspections,
auto-generation of verification/re-repair dispatch tasks, and threshold checks.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.audit_log import AuditLog
from src.models.building_assignment import BuildingAssignment
from src.models.dispatch_task import DispatchTask, TaskPriority, TaskStatus
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Category-specific verification thresholds
# ---------------------------------------------------------------------------

VERIFICATION_THRESHOLDS: dict[str, dict[str, Any]] = {
    "LEGAL_MOLD": {
        "max_moisture_pct": 15,
        "min_photos": 2,
        "requires_tenant_signoff": True,
        "min_evidence_readiness": 90,
    },
    "STRUCTURAL_ROOF": {
        "min_photos": 1,
        "requires_dry_test": True,
        "min_evidence_readiness": 80,
    },
    "MEP_PLUMBING": {
        "min_photos": 1,
        "requires_pressure_test": True,
        "min_evidence_readiness": 85,
    },
    "_DEFAULT": {
        "min_photos": 1,
        "min_evidence_readiness": 70,
    },
}


# ---------------------------------------------------------------------------
# Valid status transitions
# ---------------------------------------------------------------------------

VALID_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.DETECTED: {TicketStatus.ASSIGNED},
    TicketStatus.ASSIGNED: {TicketStatus.INSPECTED},
    TicketStatus.INSPECTED: {TicketStatus.WORK_DONE, TicketStatus.RESOLVED},
    TicketStatus.WORK_DONE: {TicketStatus.VERIFIED},
    TicketStatus.VERIFIED: {TicketStatus.RESOLVED},
    TicketStatus.RESOLVED: set(),
}


def get_thresholds(category: str) -> dict[str, Any]:
    """Get verification thresholds for a category."""
    return VERIFICATION_THRESHOLDS.get(category, VERIFICATION_THRESHOLDS["_DEFAULT"])


# ---------------------------------------------------------------------------
# Delta computation
# ---------------------------------------------------------------------------


def _extract_moisture_readings(inspections: list[Inspection]) -> dict[str, float]:
    """Extract moisture readings from inspection metadata."""
    readings: dict[str, float] = {}
    for insp in inspections:
        meta = insp.metadata_ if hasattr(insp, "metadata_") else None
        if not meta or not isinstance(meta, dict):
            continue
        for key in ("moisture_readings", "moisture_scan", "moisture"):
            data = meta.get(key)
            if not data:
                continue
            if isinstance(data, dict):
                for zone, value in data.items():
                    if isinstance(value, (int, float)):
                        # Keep worst (highest) reading per zone
                        if zone not in readings or value > readings[zone]:
                            readings[zone] = float(value)
            elif isinstance(data, list):
                for i, value in enumerate(data):
                    if isinstance(value, (int, float)):
                        zone = f"zone_{i}"
                        if zone not in readings or value > readings[zone]:
                            readings[zone] = float(value)
    return readings


def compute_inspection_delta(
    baseline_inspections: list[Inspection],
    verification_inspections: list[Inspection],
    category: str,
) -> dict[str, Any]:
    """Compute delta between baseline and verification inspections.

    Returns a dict with pre_fix, post_fix, delta, and meets_threshold.
    """
    thresholds = get_thresholds(category)

    pre_moisture = _extract_moisture_readings(baseline_inspections)
    post_moisture = _extract_moisture_readings(verification_inspections)

    pre_photos = []
    for insp in baseline_inspections:
        pre_photos.extend(insp.photo_urls or [])

    post_photos = []
    for insp in verification_inspections:
        post_photos.extend(insp.photo_urls or [])

    # Compute moisture delta
    moisture_change_pct: float | None = None
    if pre_moisture and post_moisture:
        # Average across zones that have both readings
        common_zones = set(pre_moisture.keys()) & set(post_moisture.keys())
        if common_zones:
            pre_avg = sum(pre_moisture[z] for z in common_zones) / len(common_zones)
            post_avg = sum(post_moisture[z] for z in common_zones) / len(common_zones)
            moisture_change_pct = post_avg - pre_avg
        elif post_moisture:
            # No common zones but we have post readings — use overall post avg
            post_avg = sum(post_moisture.values()) / len(post_moisture)
            pre_avg = sum(pre_moisture.values()) / len(pre_moisture) if pre_moisture else 0
            moisture_change_pct = post_avg - pre_avg

    # Determine verdict
    max_moisture = thresholds.get("max_moisture_pct")
    if post_moisture and max_moisture is not None:
        post_max = max(post_moisture.values())
        if post_max <= max_moisture:
            verdict = "success"
            meets_threshold = True
        elif moisture_change_pct is not None and moisture_change_pct < 0:
            verdict = "improved"
            meets_threshold = False
        else:
            verdict = "critical"
            meets_threshold = False
    elif not pre_moisture and not post_moisture:
        # No moisture data — check photo count
        min_photos = thresholds.get("min_photos", 1)
        if len(post_photos) >= min_photos:
            verdict = "success"
            meets_threshold = True
        else:
            verdict = "no_data"
            meets_threshold = False
    else:
        # Has some data — default to success if we have post photos
        min_photos = thresholds.get("min_photos", 1)
        meets_threshold = len(post_photos) >= min_photos
        verdict = "success" if meets_threshold else "improved"

    return {
        "pre_fix": {
            "moisture_readings": pre_moisture or None,
            "photo_count": len(pre_photos),
        },
        "post_fix": {
            "moisture_readings": post_moisture or None,
            "photo_count": len(post_photos),
        },
        "delta": {
            "moisture_change_pct": round(moisture_change_pct, 1) if moisture_change_pct is not None else None,
            "verdict": verdict,
            "meets_threshold": meets_threshold,
        },
        "meets_threshold": meets_threshold,
    }


# ---------------------------------------------------------------------------
# Auto-task generation
# ---------------------------------------------------------------------------


async def create_verification_task(
    session: AsyncSession,
    ticket: Ticket,
    org_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
) -> DispatchTask | None:
    """Create a verification dispatch task for a ticket that moved to WORK_DONE.

    Finds assigned caretakers for the building and creates an urgent task.
    """
    # Find caretakers assigned to this building
    result = await session.execute(
        select(BuildingAssignment.user_id).where(
            BuildingAssignment.building_id == ticket.building_id
        )
    )
    caretaker_ids = [row[0] for row in result.all()]

    assigned_to = caretaker_ids[0] if caretaker_ids else None

    task = DispatchTask(
        building_id=ticket.building_id,
        assigned_to=assigned_to,
        title=f"Verification: {ticket.category} - {ticket.description_clean[:80]}",
        message=(
            f"Post-fix verification required for ticket {ticket.id}. "
            f"Vendor claims work is done. Please perform a verification inspection "
            f"to confirm the fix is effective."
        ),
        priority=TaskPriority.URGENT,
        status=TaskStatus.PENDING,
        ticket_ids=None,  # ARRAY columns — use None for SQLite compat
        task_type="verification",
        source_ticket_id=ticket.id,
        org_id=org_id,
    )
    session.add(task)

    # Audit log (only if user context is available)
    if user_id is not None:
        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=user_id,
            action="verification_task_created",
            details={
                "task_type": "verification",
                "assigned_to": str(assigned_to) if assigned_to else None,
                "building_id": str(ticket.building_id),
            },
            org_id=org_id,
        ))

    # Send notifications (fire-and-forget)
    try:
        from src.services.notification_service import create_notification_for_role
        from src.models.user import UserRole

        await create_notification_for_role(
            session,
            org_id=org_id,
            role=UserRole.CARETAKER,
            type="verification_required",
            title=f"Verification needed: {ticket.category}",
            body=f"Post-fix verification required for {ticket.description_clean[:100]}",
            data={"ticket_id": str(ticket.id), "task_type": "verification"},
        )
    except Exception:
        logger.exception("Failed to send verification notification")

    await session.flush()
    return task


async def create_re_repair_task(
    session: AsyncSession,
    ticket: Ticket,
    org_id: uuid.UUID,
    reason: str,
    user_id: uuid.UUID | None = None,
) -> DispatchTask:
    """Create a re-repair task when verification fails.

    Keeps the ticket at WORK_DONE and notifies PM users.
    """
    result = await session.execute(
        select(BuildingAssignment.user_id).where(
            BuildingAssignment.building_id == ticket.building_id
        )
    )
    caretaker_ids = [row[0] for row in result.all()]
    assigned_to = caretaker_ids[0] if caretaker_ids else None

    task = DispatchTask(
        building_id=ticket.building_id,
        assigned_to=assigned_to,
        title=f"Re-repair: {ticket.category} - {ticket.description_clean[:80]}",
        message=(
            f"Verification failed for ticket {ticket.id}. "
            f"Reason: {reason}. Vendor must re-do the repair."
        ),
        priority=TaskPriority.URGENT,
        status=TaskStatus.PENDING,
        ticket_ids=None,
        task_type="re_repair",
        source_ticket_id=ticket.id,
        org_id=org_id,
    )
    session.add(task)

    # Audit log (only if user context is available)
    if user_id is not None:
        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=user_id,
            action="re_repair_required",
            details={
                "reason": reason,
                "task_type": "re_repair",
            },
            org_id=org_id,
        ))

    # Notify PM users
    try:
        from src.services.notification_service import create_notification_for_role
        from src.models.user import UserRole

        await create_notification_for_role(
            session,
            org_id=org_id,
            role=UserRole.PM,
            type="re_repair_required",
            title=f"Re-repair needed: {ticket.category}",
            body=f"Verification failed: {reason}",
            data={"ticket_id": str(ticket.id), "task_type": "re_repair"},
        )
    except Exception:
        logger.exception("Failed to send re-repair notification")

    await session.flush()
    return task
