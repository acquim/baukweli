"""Scheduled digest service — computes and sends periodic email summaries."""

import asyncio
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.organization import Organization
from src.models.ticket import Ticket, TicketStatus

logger = logging.getLogger(__name__)


async def compute_digest_data(session: AsyncSession, org_id: UUID) -> dict[str, Any]:
    """Gather KPIs, SLA overview, and ticket aging for a digest email."""
    # Total tickets
    total_tickets = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id).where(Ticket.org_id == org_id).subquery()
        )
    ) or 0

    # Unresolved tickets
    unresolved = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id).where(
                Ticket.org_id == org_id,
                Ticket.status != TicketStatus.RESOLVED,
            ).subquery()
        )
    ) or 0

    # Ghost tickets
    ghost_count = await session.scalar(
        select(func.count()).select_from(
            select(Ticket.id).where(
                Ticket.org_id == org_id,
                Ticket.is_ghost == True,  # noqa: E712
            ).subquery()
        )
    ) or 0

    # SLA overview
    from src.services.sla import compute_sla_overview
    sla = await compute_sla_overview(session, org_id)

    # Weighted evidence metrics
    from src.services.evidence_analyzer import compute_weighted_evidence_avg
    weighted = await compute_weighted_evidence_avg(session, org_id)

    # Top risk buildings
    top_risk_buildings: list[dict[str, Any]] = []
    try:
        from src.services.risk_predictor import predict_portfolio_risk
        risk_data = await predict_portfolio_risk(session, org_id)
        top_risk_buildings = risk_data.get("buildings", [])[:5]
    except Exception:
        pass

    # Warranty certificates
    warranted_count = 0
    newly_warranted = 0
    try:
        from src.models.warranty_certificate import CertificateStatus, WarrantyCertificate
        from datetime import timedelta
        warranted_count = await session.scalar(
            select(func.count()).select_from(
                select(WarrantyCertificate.id).where(
                    WarrantyCertificate.org_id == org_id,
                    WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
                ).subquery()
            )
        ) or 0
        # Newly warranted in last 30 days
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        newly_warranted = await session.scalar(
            select(func.count()).select_from(
                select(WarrantyCertificate.id).where(
                    WarrantyCertificate.org_id == org_id,
                    WarrantyCertificate.issued_at >= thirty_days_ago,
                ).subquery()
            )
        ) or 0
    except Exception:
        pass

    return {
        "total_tickets": total_tickets,
        "unresolved_tickets": unresolved,
        "ghost_tickets": ghost_count,
        "sla_compliance_pct": sla["compliance_pct"],
        "sla_breached_count": sla["breached_count"],
        "sla_at_risk_count": sla["at_risk_count"],
        "weighted_evidence_avg": weighted["weighted_evidence_avg"],
        "critical_gap_count": weighted["critical_gap_count"],
        "high_liability_gap_count": weighted["high_liability_gap_count"],
        "top_risk_buildings": top_risk_buildings,
        "warranted_buildings_count": warranted_count,
        "newly_warranted": newly_warranted,
        "generated_at": datetime.utcnow().isoformat(),
    }


def _render_warranty_callout(data: dict[str, Any]) -> str:
    """Render a green callout for newly warranted buildings."""
    newly = data.get("newly_warranted", 0)
    if newly <= 0:
        return ""
    return f"""
<div style="margin-top: 16px; padding: 12px; background: #F0FFF4; border-left: 4px solid #00C853; border-radius: 4px;">
<strong style="color: #00C853;">Newly Certified: {newly} building(s)</strong>
<p style="color: #666; font-size: 13px; margin: 4px 0 0;">
{newly} building(s) received warranty certificates this period.
View the buildings page for details.
</p>
</div>"""


def render_digest_html(data: dict[str, Any], org_name: str, period: str = "weekly") -> str:
    """Render a digest email as HTML."""
    weighted_avg = data.get("weighted_evidence_avg", 0)
    critical_gaps = data.get("critical_gap_count", 0)
    high_liability = data.get("high_liability_gap_count", 0)

    # Liability shield bar color
    if weighted_avg >= 75:
        shield_color = "#00C853"
        shield_label = "Strong"
    elif weighted_avg >= 50:
        shield_color = "#FFAB00"
        shield_label = "Moderate"
    else:
        shield_color = "#FF3B30"
        shield_label = "At Risk"

    # Top risk buildings section
    top_buildings = data.get("top_risk_buildings", [])
    buildings_html = ""
    if top_buildings:
        rows = ""
        for b in top_buildings:
            addr = b.get("address", "Unknown")[:40]
            score = b.get("predicted_risk", 0)
            trajectory = b.get("trajectory", "stable")
            arrow = {"rising": "&#9650;", "declining": "&#9660;"}.get(trajectory, "&#8212;")
            rows += f'<tr><td style="padding: 6px 8px; border-bottom: 1px solid #eee;">{addr}</td><td style="padding: 6px 8px; border-bottom: 1px solid #eee; text-align: right;">{score:.0f}</td><td style="padding: 6px 8px; border-bottom: 1px solid #eee; text-align: center;">{arrow}</td></tr>'
        buildings_html = f"""
<h3 style="color: #333; margin-top: 20px;">Top Risk Buildings</h3>
<table style="width: 100%; border-collapse: collapse; font-size: 13px;">
<tr style="background: #f8f9fa;"><th style="text-align: left; padding: 6px 8px;">Building</th><th style="text-align: right; padding: 6px 8px;">Risk</th><th style="text-align: center; padding: 6px 8px;">Trend</th></tr>
{rows}
</table>"""

    # Critical gaps callout
    gaps_html = ""
    if critical_gaps > 0:
        gaps_html = f"""
<div style="margin-top: 16px; padding: 12px; background: #FFF3F0; border-left: 4px solid #FF3B30; border-radius: 4px;">
<strong style="color: #FF3B30;">Critical Evidence Gaps: {critical_gaps}</strong>
<p style="color: #666; font-size: 13px; margin: 4px 0 0;">
{high_liability} in high-liability categories (LEGAL_MOLD / SAFETY_FIRE).
Review the compliance dashboard to dispatch re-inspections.
</p>
</div>"""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Baukweli {period.title()} Digest</title></head>
<body style="font-family: sans-serif; max-width: 600px; margin: auto; padding: 20px;">
<h1 style="color: #333;">Baukweli {period.title()} Digest</h1>
<h2 style="color: #666;">{org_name}</h2>

<div style="margin: 16px 0; padding: 12px; background: #f8f9fa; border-radius: 8px;">
<div style="font-size: 12px; color: #888; margin-bottom: 4px;">Liability Shield Status</div>
<div style="display: flex; align-items: center; gap: 8px;">
<div style="flex: 1; height: 8px; background: #eee; border-radius: 4px; overflow: hidden;">
<div style="width: {weighted_avg}%; height: 100%; background: {shield_color}; border-radius: 4px;"></div>
</div>
<span style="font-weight: bold; color: {shield_color}; font-size: 14px;">{weighted_avg:.0f}% {shield_label}</span>
</div>
</div>

<table style="width: 100%; border-collapse: collapse;">
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Total Tickets</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{data.get('total_tickets', 0)}</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Unresolved</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{data.get('unresolved_tickets', 0)}</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Ghost Tickets</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{data.get('ghost_tickets', 0)}</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>SLA Compliance</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{data.get('sla_compliance_pct', 0)}%</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>SLA Breached</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{data.get('sla_breached_count', 0)}</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Weighted Evidence Avg</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right;">{weighted_avg:.1f}%</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Critical Gaps</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right; color: {'#FF3B30' if critical_gaps > 0 else '#333'};">{critical_gaps}</td></tr>
<tr><td style="padding: 8px; border-bottom: 1px solid #eee;"><strong>Warranted Buildings</strong></td>
    <td style="padding: 8px; border-bottom: 1px solid #eee; text-align: right; color: {'#00C853' if data.get('warranted_buildings_count', 0) > 0 else '#333'};">{data.get('warranted_buildings_count', 0)}</td></tr>
</table>

{gaps_html}
{_render_warranty_callout(data)}
{buildings_html}

<div style="margin-top: 20px; padding-top: 16px; border-top: 2px solid #00F2FF;">
<p style="color: #888; font-size: 12px;">
<a href="/compliance" style="color: #00F2FF; text-decoration: none; font-weight: bold;">View Compliance Dashboard &rarr;</a>
</p>
<p style="color: #999; font-size: 11px;">Generated: {data.get('generated_at', '')}</p>
</div>
</body></html>"""


def _is_digest_due(org: Organization) -> bool:
    """Check if a digest email is due based on org settings."""
    digest_settings = (org.settings or {}).get("digest", {})
    frequency = digest_settings.get("frequency", "disabled")
    if frequency == "disabled":
        return False

    last_sent_str = digest_settings.get("last_sent_at")
    if not last_sent_str:
        return True  # Never sent before

    from datetime import timedelta
    last_sent = datetime.fromisoformat(last_sent_str)
    now = datetime.utcnow()

    if frequency == "weekly":
        return (now - last_sent) >= timedelta(days=7)
    elif frequency == "monthly":
        return (now - last_sent) >= timedelta(days=30)
    return False


async def digest_loop():
    """Background loop: checks each org's digest settings and sends if due."""
    from src.config import get_settings
    from src.core.database import get_async_session

    settings = get_settings()
    interval = settings.digest_check_interval_hours * 3600
    if interval <= 0:
        return

    logger.info("Digest loop started (interval: %dh)", settings.digest_check_interval_hours)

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
                        if not _is_digest_due(org):
                            continue

                        digest_settings = (org.settings or {}).get("digest", {})
                        data = await compute_digest_data(session, org.id)
                        html = render_digest_html(data, org.name, digest_settings.get("frequency", "weekly"))

                        # Send email if SMTP is configured
                        if settings.smtp_enabled:
                            from src.services.email_sender import send_email
                            recipients = digest_settings.get("recipients", [])
                            for recipient in recipients:
                                try:
                                    await send_email(
                                        to=recipient,
                                        subject=f"Baukweli {digest_settings.get('frequency', 'Weekly').title()} Digest — {org.name}",
                                        html=html,
                                    )
                                except Exception:
                                    logger.exception("Failed to send digest to %s", recipient)

                        # Create notification
                        from src.services.notification_service import create_notification_for_role
                        from src.models.user import UserRole
                        await create_notification_for_role(
                            session,
                            org_id=org.id,
                            role=UserRole.PM,
                            type="digest_ready",
                            title=f"{digest_settings.get('frequency', 'Weekly').title()} digest is ready",
                            body=f"SLA compliance: {data['sla_compliance_pct']}%, {data['unresolved_tickets']} unresolved tickets",
                        )

                        # Update last_sent_at
                        if org.settings is None:
                            org.settings = {}
                        digest_cfg = org.settings.get("digest", {})
                        digest_cfg["last_sent_at"] = datetime.utcnow().isoformat()
                        org.settings = {**org.settings, "digest": digest_cfg}

                        logger.info("Digest sent for org %s (%s)", org.id, org.name)
                    except Exception:
                        logger.exception("Digest failed for org %s", org.id)

                await session.commit()
        except Exception:
            logger.exception("Digest loop iteration failed")
