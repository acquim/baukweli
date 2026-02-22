"""Background sentinel scheduler for periodic vendor governance checks."""

import asyncio
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.dashboard import SentinelAlert
from src.api.v1.schemas.organization import VendorGovernanceSettings
from src.models.organization import Organization
from src.models.vendor import Vendor

logger = logging.getLogger(__name__)

# Governance defaults
_GOVERNANCE_DEFAULTS = VendorGovernanceSettings().model_dump()
_STATUS_SEVERITY = {"active": 0, "warning": 1, "probation": 2, "block": 3, "blocked": 3}
_HIGH_LIABILITY_CATEGORIES = {"LEGAL_MOLD", "SAFETY_FIRE"}


async def run_sentinel_check(session: AsyncSession, org_id: UUID) -> list[SentinelAlert]:
    """Run sentinel governance check for a single org. Returns list of alerts."""
    result = await session.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        return []

    custom_settings = (org.settings or {}).get("vendor_governance", {})
    thresholds = {**_GOVERNANCE_DEFAULTS, **custom_settings}
    gov = VendorGovernanceSettings(**thresholds)

    result = await session.execute(
        select(Vendor)
        .where(Vendor.org_id == org_id)
        .options(selectinload(Vendor.tickets))
    )
    vendors = result.scalars().all()

    alerts: list[SentinelAlert] = []

    for vendor in vendors:
        total = len(vendor.tickets)
        if total < gov.min_tickets_for_action:
            continue

        ghost_count = sum(1 for t in vendor.tickets if t.is_ghost)
        ghost_rate = round(ghost_count / total * 100, 1) if total > 0 else 0.0

        cat_counts: dict[str, int] = {}
        cat_ghost: dict[str, int] = {}
        for t in vendor.tickets:
            cat_counts[t.category] = cat_counts.get(t.category, 0) + 1
            if t.is_ghost:
                cat_ghost[t.category] = cat_ghost.get(t.category, 0) + 1

        is_high_liability = any(
            cat in _HIGH_LIABILITY_CATEGORIES for cat in cat_counts
        )

        multiplier = gov.high_liability_multiplier if is_high_liability else 1.0
        eff_block = gov.block_ghost_rate / multiplier
        eff_probation = gov.probation_ghost_rate / multiplier
        eff_warning = gov.warning_ghost_rate / multiplier

        recommended: str | None = None
        threshold_breached = 0.0
        if ghost_rate > eff_block:
            recommended = "block"
            threshold_breached = eff_block
        elif ghost_rate > eff_probation:
            recommended = "probation"
            threshold_breached = eff_probation
        elif ghost_rate > eff_warning:
            recommended = "warning"
            threshold_breached = eff_warning

        if recommended is None:
            continue

        current_sev = _STATUS_SEVERITY.get(vendor.vendor_status or "active", 0)
        rec_sev = _STATUS_SEVERITY.get(recommended, 0)
        if rec_sev <= current_sev:
            continue

        categories_at_risk = []
        for cat, count in cat_counts.items():
            if count < 3:
                continue
            cat_ghost_count = cat_ghost.get(cat, 0)
            cat_rate = cat_ghost_count / count * 100
            cat_multiplier = gov.high_liability_multiplier if cat in _HIGH_LIABILITY_CATEGORIES else 1.0
            if cat_rate > gov.warning_ghost_rate / cat_multiplier:
                categories_at_risk.append(cat)

        alerts.append(SentinelAlert(
            vendor_id=vendor.id,
            vendor_name=vendor.name,
            current_status=vendor.vendor_status or "active",
            recommended_action=recommended,
            ghost_rate_pct=ghost_rate,
            threshold_breached=round(threshold_breached, 1),
            categories_at_risk=sorted(categories_at_risk),
            total_tickets=total,
            is_high_liability=is_high_liability,
        ))

    alerts.sort(key=lambda a: a.ghost_rate_pct, reverse=True)
    return alerts


async def _fire_sentinel_webhooks(session: AsyncSession, org: Organization, alerts: list[SentinelAlert]):
    """Fire sentinel_alerts webhook if configured for this org."""
    try:
        webhooks = (org.settings or {}).get("webhooks", {})
        config = webhooks.get("sentinel_alerts", {})
        if config.get("enabled") and config.get("url") and alerts:
            from src.services.webhook_sender import send_webhook
            await send_webhook(
                url=config["url"],
                secret=config.get("secret", ""),
                event="sentinel_alerts",
                payload={
                    "org_name": org.name,
                    "alert_count": len(alerts),
                    "alerts": [
                        {
                            "vendor_name": a.vendor_name,
                            "ghost_rate_pct": a.ghost_rate_pct,
                            "recommended_action": a.recommended_action,
                            "categories_at_risk": a.categories_at_risk,
                        }
                        for a in alerts
                    ],
                },
            )
    except Exception:
        logger.exception("Failed to fire sentinel webhook for org %s", org.id)


async def sla_check_loop():
    """Periodically check for SLA breaches and create notifications."""
    from src.config import get_settings
    from src.core.database import get_async_session

    settings = get_settings()
    interval = settings.sla_check_interval_hours * 3600
    if interval <= 0:
        return

    logger.info("SLA check loop started (interval: %dh)", settings.sla_check_interval_hours)

    while True:
        await asyncio.sleep(interval)
        try:
            async for session in get_async_session():
                result = await session.execute(
                    select(Organization).where(Organization.is_platform == False)  # noqa: E712
                )
                orgs = result.scalars().all()

                for org in orgs:
                    try:
                        from src.services.sla import find_breached_tickets
                        from src.services.notification_service import create_notification_for_role
                        from src.models.user import UserRole

                        breached = await find_breached_tickets(session, org.id, org)
                        for ticket in breached:
                            await create_notification_for_role(
                                session,
                                org_id=org.id,
                                role=UserRole.PM,
                                type="sla_breach",
                                title=f"SLA breached: {ticket.description_clean[:80]}",
                                body=f"Ticket in {ticket.category} has exceeded resolution deadline.",
                                data={"ticket_id": str(ticket.id), "category": ticket.category},
                            )
                        if breached:
                            logger.info(
                                "SLA: %d breach(es) for org %s (%s)",
                                len(breached), org.id, org.name,
                            )
                    except Exception:
                        logger.exception("SLA check failed for org %s", org.id)

                await session.commit()
        except Exception:
            logger.exception("SLA check loop iteration failed")


async def sentinel_loop():
    """Periodically run sentinel checks for all orgs with vendor_governance settings."""
    from src.config import get_settings
    from src.core.database import get_async_session

    settings = get_settings()
    interval = settings.sentinel_check_interval_hours * 3600
    if interval <= 0:
        return

    logger.info("Sentinel loop started (interval: %dh)", settings.sentinel_check_interval_hours)

    while True:
        await asyncio.sleep(interval)
        try:
            async for session in get_async_session():
                result = await session.execute(
                    select(Organization).where(Organization.is_platform == False)  # noqa: E712
                )
                orgs = result.scalars().all()

                for org in orgs:
                    try:
                        alerts = await run_sentinel_check(session, org.id)
                        if alerts:
                            logger.info(
                                "Sentinel: %d alert(s) for org %s (%s)",
                                len(alerts), org.id, org.name,
                            )
                            await _fire_sentinel_webhooks(session, org, alerts)
                    except Exception:
                        logger.exception("Sentinel check failed for org %s", org.id)

                await session.commit()
        except Exception:
            logger.exception("Sentinel loop iteration failed")
