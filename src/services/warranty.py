"""Warranty certificate eligibility engine and issuance logic."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.warranty_certificate import CertificateStatus, WarrantyCertificate
from src.services.evidence_analyzer import (
    _HIGH_LIABILITY_CATEGORIES,
    analyze_ticket_gaps,
)
from src.services.sla import compute_sla_status
from src.utils.hashing import compute_content_hash

logger = logging.getLogger(__name__)

# Certificate validity period
CERTIFICATE_VALIDITY_MONTHS = 12


async def check_building_eligibility(
    session: AsyncSession,
    org_id: UUID,
    building_id: UUID,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Check whether a building qualifies for a warranty certificate.

    Three checks:
    1. Evidence Airtight — all high-liability tickets in last 12 months have
       weighted evidence score = 100%
    2. Zero Ghost Clusters — no unresolved ghost tickets for the building
    3. Clean SLA — no SLA-breached tickets in last 12 months

    Returns:
        {
            "eligible": bool,
            "checks": [{"name": str, "passed": bool, "detail": str}, ...],
            "evidence_snapshot": dict | None,  # only when eligible
        }
    """
    if now is None:
        now = datetime.utcnow()

    twelve_months_ago = now - timedelta(days=365)

    # Fetch building
    building_result = await session.execute(
        select(Building).where(Building.id == building_id, Building.org_id == org_id)
    )
    building = building_result.scalar_one_or_none()
    if not building:
        return {
            "eligible": False,
            "checks": [{"name": "building_exists", "passed": False, "detail": "Building not found"}],
            "evidence_snapshot": None,
        }

    # Fetch all tickets for this building
    tickets_result = await session.execute(
        select(Ticket)
        .where(
            Ticket.building_id == building_id,
            Ticket.org_id == org_id,
        )
        .options(selectinload(Ticket.inspections))
    )
    all_tickets = tickets_result.scalars().all()

    # --- Check 1: Evidence Airtight ---
    # High-liability tickets created in last 12 months must have 100% weighted score
    high_liability_tickets = [
        t for t in all_tickets
        if t.category in _HIGH_LIABILITY_CATEGORIES
        and t.ticket_created_at.replace(tzinfo=None) >= twelve_months_ago
    ]

    evidence_passed = True
    evidence_detail = "No high-liability tickets in the last 12 months"
    total_hl_tickets = len(high_liability_tickets)
    perfect_count = 0

    if high_liability_tickets:
        for ticket in high_liability_tickets:
            inspections = list(ticket.inspections) if ticket.inspections else []
            gap = analyze_ticket_gaps(ticket, inspections)
            if gap["weighted_score"] >= 100.0:
                perfect_count += 1
            else:
                evidence_passed = False

        if evidence_passed:
            evidence_detail = f"All {total_hl_tickets} high-liability tickets have 100% evidence"
        else:
            evidence_detail = f"{perfect_count}/{total_hl_tickets} high-liability tickets at 100%"

    check_evidence = {
        "name": "evidence_airtight",
        "passed": evidence_passed,
        "detail": evidence_detail,
    }

    # --- Check 2: Zero Ghost Clusters ---
    unresolved_ghosts = [
        t for t in all_tickets
        if t.is_ghost and t.status != TicketStatus.RESOLVED
    ]
    ghost_passed = len(unresolved_ghosts) == 0
    ghost_detail = (
        "No unresolved ghost tickets"
        if ghost_passed
        else f"{len(unresolved_ghosts)} unresolved ghost ticket(s)"
    )

    check_ghost = {
        "name": "zero_ghost_clusters",
        "passed": ghost_passed,
        "detail": ghost_detail,
    }

    # --- Check 3: Clean SLA ---
    # No breached tickets in last 12 months
    recent_tickets = [
        t for t in all_tickets
        if t.ticket_created_at.replace(tzinfo=None) >= twelve_months_ago
    ]
    breached_count = 0
    for ticket in recent_tickets:
        sla = compute_sla_status(ticket.ticket_created_at, ticket.category, now=now)
        if sla["status"] == "breached":
            breached_count += 1

    sla_passed = breached_count == 0
    sla_detail = (
        "No SLA breaches in the last 12 months"
        if sla_passed
        else f"{breached_count} SLA breach(es) in the last 12 months"
    )

    check_sla = {
        "name": "clean_sla",
        "passed": sla_passed,
        "detail": sla_detail,
    }

    eligible = evidence_passed and ghost_passed and sla_passed
    checks = [check_evidence, check_ghost, check_sla]

    # Build evidence snapshot when eligible
    evidence_snapshot = None
    if eligible:
        evidence_snapshot = _build_evidence_snapshot(
            building, all_tickets, high_liability_tickets, now
        )

    return {
        "eligible": eligible,
        "checks": checks,
        "evidence_snapshot": evidence_snapshot,
    }


def _build_evidence_snapshot(
    building: Building,
    all_tickets: list[Ticket],
    high_liability_tickets: list[Ticket],
    now: datetime,
) -> dict[str, Any]:
    """Build a frozen evidence snapshot for a certificate."""
    total_inspections = sum(
        len(t.inspections) if t.inspections else 0 for t in all_tickets
    )
    return {
        "building_address": building.address,
        "building_erp_id": building.erp_id,
        "total_tickets": len(all_tickets),
        "high_liability_tickets": len(high_liability_tickets),
        "total_inspections": total_inspections,
        "categories_covered": sorted({t.category for t in high_liability_tickets}),
        "computed_at": now.isoformat(),
    }


async def issue_certificate(
    session: AsyncSession,
    org_id: UUID,
    building_id: UUID,
    evidence_snapshot: dict[str, Any],
    *,
    now: datetime | None = None,
) -> WarrantyCertificate:
    """Create and persist a warranty certificate."""
    if now is None:
        now = datetime.utcnow()

    cert_number = f"BKW-WC-{str(building_id)[:8].upper()}-{now.strftime('%Y%m%d')}"
    evidence_hash = compute_content_hash(evidence_snapshot)
    expires_at = now + timedelta(days=365)

    cert = WarrantyCertificate(
        org_id=org_id,
        building_id=building_id,
        certificate_number=cert_number,
        status=CertificateStatus.ACTIVE.value,
        issued_at=now,
        expires_at=expires_at,
        evidence_snapshot=evidence_snapshot,
        evidence_hash=evidence_hash,
    )
    session.add(cert)
    await session.flush()
    return cert


async def revoke_certificate(
    session: AsyncSession,
    cert_id: UUID,
    reason: str,
    *,
    now: datetime | None = None,
) -> WarrantyCertificate | None:
    """Revoke an active warranty certificate."""
    if now is None:
        now = datetime.utcnow()

    result = await session.execute(
        select(WarrantyCertificate).where(WarrantyCertificate.id == cert_id)
    )
    cert = result.scalar_one_or_none()
    if not cert:
        return None

    cert.status = CertificateStatus.REVOKED.value
    cert.revoked_at = now
    cert.revocation_reason = reason
    await session.flush()
    return cert


async def check_and_issue_for_org(
    session: AsyncSession,
    org_id: UUID,
    *,
    now: datetime | None = None,
) -> list[WarrantyCertificate]:
    """Check all buildings in an org and issue certificates for newly eligible ones.

    Skips buildings that already have an active certificate.
    Returns list of newly issued certificates.
    """
    if now is None:
        now = datetime.utcnow()

    # Get all buildings for the org
    buildings_result = await session.execute(
        select(Building).where(Building.org_id == org_id)
    )
    buildings = buildings_result.scalars().all()

    # Get existing active certificates
    active_certs_result = await session.execute(
        select(WarrantyCertificate.building_id).where(
            WarrantyCertificate.org_id == org_id,
            WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
        )
    )
    certified_building_ids = {row for row in active_certs_result.scalars().all()}

    newly_issued: list[WarrantyCertificate] = []

    for building in buildings:
        if building.id in certified_building_ids:
            continue

        eligibility = await check_building_eligibility(
            session, org_id, building.id, now=now
        )
        if not eligibility["eligible"]:
            continue

        cert = await issue_certificate(
            session, org_id, building.id, eligibility["evidence_snapshot"], now=now
        )
        newly_issued.append(cert)
        logger.info(
            "Warranty certificate issued: %s for building %s",
            cert.certificate_number, building.id,
        )

    return newly_issued


async def expire_stale_certificates(
    session: AsyncSession,
    org_id: UUID,
    *,
    now: datetime | None = None,
) -> list[WarrantyCertificate]:
    """Find active certificates past their expiry date and mark them expired."""
    if now is None:
        now = datetime.utcnow()

    result = await session.execute(
        select(WarrantyCertificate).where(
            WarrantyCertificate.org_id == org_id,
            WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
            WarrantyCertificate.expires_at < now,
        )
    )
    expired = result.scalars().all()

    for cert in expired:
        cert.status = CertificateStatus.EXPIRED.value
        logger.info("Warranty certificate expired: %s", cert.certificate_number)

    if expired:
        await session.flush()

    return list(expired)
