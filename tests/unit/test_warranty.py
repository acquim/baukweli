"""Tests for warranty certificate eligibility, issuance, and API endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.notification import Notification
from src.models.ticket import Ticket, TicketStatus
from src.models.warranty_certificate import CertificateStatus, WarrantyCertificate


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def warranty_building(async_session: AsyncSession, test_org):
    """Create a building for warranty testing."""
    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000c01"),
        erp_id="B-WARRANTY-001",
        address="42 Warranty Street",
        org_id=test_org.id,
    )
    async_session.add(building)
    await async_session.flush()
    return building


@pytest_asyncio.fixture
async def eligible_building(async_session: AsyncSession, test_org, test_user, warranty_building):
    """Building with all eligibility criteria met.

    Since photo_urls is ARRAY and can't bind Python lists in SQLite tests,
    we use only resolved non-ghost MEP_PLUMBING tickets (non-high-liability)
    so the evidence_airtight check passes trivially ("No high-liability tickets
    in the last 12 months"). Ghost and SLA checks also pass.
    """
    now = datetime.utcnow()
    # Create resolved, non-ghost, non-high-liability tickets with recent SLA
    for i in range(2):
        t = Ticket(
            id=uuid.UUID(f"00000000-0000-4000-a000-0000000c0{i+1:03x}"),
            building_id=warranty_building.id,
            raw_text=f"Warranty test ticket {i}",
            description_clean=f"Warranty test ticket {i}",
            category="MEP_PLUMBING",
            status=TicketStatus.RESOLVED,
            ticket_created_at=now - timedelta(days=5),
            org_id=test_org.id,
            is_ghost=False,
        )
        async_session.add(t)
    await async_session.flush()
    return warranty_building


@pytest_asyncio.fixture
async def ineligible_building_ghost(async_session: AsyncSession, test_org, test_user, warranty_building):
    """Building with an unresolved ghost ticket — should fail ghost check."""
    now = datetime.utcnow()
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-0000000c0010"),
        building_id=warranty_building.id,
        raw_text="Ghost ticket",
        description_clean="Ghost ticket",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
        is_ghost=True,
    )
    async_session.add(t)
    await async_session.flush()
    return warranty_building


@pytest_asyncio.fixture
async def active_certificate(async_session: AsyncSession, test_org, warranty_building):
    """Create an active warranty certificate."""
    now = datetime.utcnow()
    cert = WarrantyCertificate(
        id=uuid.UUID("00000000-0000-4000-a000-0000000f0001"),
        org_id=test_org.id,
        building_id=warranty_building.id,
        certificate_number="BKW-WC-TEST0001-20260101",
        status=CertificateStatus.ACTIVE.value,
        issued_at=now - timedelta(days=30),
        expires_at=now + timedelta(days=335),
        evidence_snapshot={"total_tickets": 2, "high_liability_tickets": 2},
        evidence_hash="abc123def456",
    )
    async_session.add(cert)
    await async_session.flush()
    return cert


# ---------------------------------------------------------------------------
# Eligibility service tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_eligible_building_passes_all_checks(async_session, test_org, eligible_building):
    """Building with full evidence, no ghosts, clean SLA should be eligible."""
    from src.services.warranty import check_building_eligibility

    result = await check_building_eligibility(async_session, test_org.id, eligible_building.id)
    assert result["eligible"] is True
    for check in result["checks"]:
        assert check["passed"] is True, f"Check {check['name']} failed: {check['detail']}"
    assert result["evidence_snapshot"] is not None


@pytest.mark.asyncio
async def test_ineligible_ghost_fails_ghost_check(async_session, test_org, ineligible_building_ghost):
    """Building with unresolved ghost should fail zero_ghost_clusters check."""
    from src.services.warranty import check_building_eligibility

    result = await check_building_eligibility(async_session, test_org.id, ineligible_building_ghost.id)
    assert result["eligible"] is False
    ghost_check = next(c for c in result["checks"] if c["name"] == "zero_ghost_clusters")
    assert ghost_check["passed"] is False
    assert "unresolved ghost" in ghost_check["detail"].lower()


@pytest.mark.asyncio
async def test_ineligible_missing_evidence(async_session, test_org, test_user, warranty_building):
    """Building with missing evidence for high-liability tickets should fail evidence check."""
    from src.services.warranty import check_building_eligibility

    now = datetime.utcnow()
    # Create a LEGAL_MOLD ticket with NO inspection
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-0000000c0020"),
        building_id=warranty_building.id,
        raw_text="No evidence mold ticket",
        description_clean="No evidence mold ticket",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        ticket_created_at=now - timedelta(days=10),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()

    result = await check_building_eligibility(async_session, test_org.id, warranty_building.id)
    assert result["eligible"] is False
    evidence_check = next(c for c in result["checks"] if c["name"] == "evidence_airtight")
    assert evidence_check["passed"] is False


@pytest.mark.asyncio
async def test_ineligible_sla_breach(async_session, test_org, test_user, warranty_building):
    """Building with SLA-breached ticket should fail clean_sla check."""
    from src.services.warranty import check_building_eligibility

    # Create a ticket old enough to breach SLA (SAFETY_FIRE has 7-day resolution)
    t = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-0000000c0030"),
        building_id=warranty_building.id,
        raw_text="Old fire ticket",
        description_clean="Old fire ticket",
        category="SAFETY_FIRE",
        status=TicketStatus.DETECTED,
        ticket_created_at=datetime.utcnow() - timedelta(days=60),
        org_id=test_org.id,
    )
    async_session.add(t)
    await async_session.flush()

    result = await check_building_eligibility(async_session, test_org.id, warranty_building.id)
    assert result["eligible"] is False
    sla_check = next(c for c in result["checks"] if c["name"] == "clean_sla")
    assert sla_check["passed"] is False
    assert "breach" in sla_check["detail"].lower()


@pytest.mark.asyncio
async def test_building_not_found(async_session, test_org):
    """Non-existent building should return ineligible."""
    from src.services.warranty import check_building_eligibility

    fake_id = uuid.UUID("00000000-0000-4000-a000-ffffffffffff")
    result = await check_building_eligibility(async_session, test_org.id, fake_id)
    assert result["eligible"] is False


# ---------------------------------------------------------------------------
# Certificate issuance tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_issue_certificate(async_session, test_org, warranty_building):
    """issue_certificate creates a DB record with correct fields."""
    from src.services.warranty import issue_certificate

    snapshot = {"total_tickets": 2, "high_liability_tickets": 2, "computed_at": "2026-01-01"}
    cert = await issue_certificate(async_session, test_org.id, warranty_building.id, snapshot)
    await async_session.commit()

    assert cert.org_id == test_org.id
    assert cert.building_id == warranty_building.id
    assert cert.status == CertificateStatus.ACTIVE.value
    assert cert.certificate_number.startswith("BKW-WC-")
    assert cert.evidence_hash is not None
    assert len(cert.evidence_hash) == 64  # SHA-256 hex


@pytest.mark.asyncio
async def test_evidence_hash_is_deterministic(async_session, test_org, warranty_building):
    """Same snapshot should produce the same hash."""
    from src.utils.hashing import compute_content_hash

    snapshot = {"total_tickets": 2, "high_liability_tickets": 2}
    hash1 = compute_content_hash(snapshot)
    hash2 = compute_content_hash(snapshot)
    assert hash1 == hash2


@pytest.mark.asyncio
async def test_duplicate_issuance_blocked(async_session, test_org, warranty_building, active_certificate):
    """check_and_issue_for_org should skip buildings with active certificates."""
    from src.services.warranty import check_and_issue_for_org

    newly_issued = await check_and_issue_for_org(async_session, test_org.id)
    # Should not issue another one since building already has active cert
    assert all(c.building_id != warranty_building.id for c in newly_issued)


# ---------------------------------------------------------------------------
# Certificate lifecycle tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_revoke_certificate(async_session, active_certificate):
    """Revoking a certificate updates status and records reason."""
    from src.services.warranty import revoke_certificate

    cert = await revoke_certificate(async_session, active_certificate.id, "Building failed re-inspection")
    await async_session.commit()

    assert cert is not None
    assert cert.status == CertificateStatus.REVOKED.value
    assert cert.revocation_reason == "Building failed re-inspection"
    assert cert.revoked_at is not None


@pytest.mark.asyncio
async def test_expire_stale_certificates(async_session, test_org, warranty_building):
    """expire_stale_certificates should mark expired certs."""
    from src.services.warranty import expire_stale_certificates

    now = datetime.utcnow()
    expired_cert = WarrantyCertificate(
        id=uuid.UUID("00000000-0000-4000-a000-0000000f0002"),
        org_id=test_org.id,
        building_id=warranty_building.id,
        certificate_number="BKW-WC-EXPIRED-20250101",
        status=CertificateStatus.ACTIVE.value,
        issued_at=now - timedelta(days=400),
        expires_at=now - timedelta(days=35),
        evidence_snapshot={},
        evidence_hash="expired123",
    )
    async_session.add(expired_cert)
    await async_session.flush()

    expired = await expire_stale_certificates(async_session, test_org.id, now=now)
    assert len(expired) == 1
    assert expired[0].status == CertificateStatus.EXPIRED.value


# ---------------------------------------------------------------------------
# API endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_eligibility_endpoint(auth_client: AsyncClient, eligible_building, test_org):
    """GET /dashboard/buildings/{id}/warranty/eligibility returns eligibility check."""
    resp = await auth_client.get(f"/api/v1/dashboard/buildings/{eligible_building.id}/warranty/eligibility")
    assert resp.status_code == 200
    data = resp.json()
    assert data["eligible"] is True
    assert data["building_id"] == str(eligible_building.id)
    assert len(data["checks"]) == 3


@pytest.mark.asyncio
async def test_issue_endpoint(auth_client: AsyncClient, eligible_building, test_org):
    """POST /dashboard/buildings/{id}/warranty/issue creates certificate."""
    resp = await auth_client.post(f"/api/v1/dashboard/buildings/{eligible_building.id}/warranty/issue")
    assert resp.status_code == 200
    data = resp.json()
    assert data["building_id"] == str(eligible_building.id)
    assert data["status"] == "active"
    assert data["certificate_number"].startswith("BKW-WC-")


@pytest.mark.asyncio
async def test_issue_duplicate_blocked(auth_client: AsyncClient, eligible_building, test_org, active_certificate):
    """Issuing when active cert exists returns 400."""
    resp = await auth_client.post(f"/api/v1/dashboard/buildings/{eligible_building.id}/warranty/issue")
    assert resp.status_code == 400
    assert "already has" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_issue_ineligible_blocked(auth_client: AsyncClient, ineligible_building_ghost, test_org):
    """Issuing for ineligible building returns 400."""
    resp = await auth_client.post(f"/api/v1/dashboard/buildings/{ineligible_building_ghost.id}/warranty/issue")
    assert resp.status_code == 400
    assert "not eligible" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_certificates(auth_client: AsyncClient, active_certificate, test_org):
    """GET /dashboard/warranty-certificates returns list."""
    resp = await auth_client.get("/api/v1/dashboard/warranty-certificates")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert len(data["certificates"]) >= 1
    cert = data["certificates"][0]
    assert cert["status"] == "active"
    assert "certificate_number" in cert


@pytest.mark.asyncio
async def test_list_certificates_filter_status(auth_client: AsyncClient, active_certificate, test_org):
    """GET /dashboard/warranty-certificates?status=expired returns empty when none expired."""
    resp = await auth_client.get("/api/v1/dashboard/warranty-certificates?status=expired")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_revoke_endpoint(auth_client: AsyncClient, active_certificate, test_org):
    """POST /dashboard/warranty-certificates/{id}/revoke revokes cert."""
    resp = await auth_client.post(
        f"/api/v1/dashboard/warranty-certificates/{active_certificate.id}/revoke",
        json={"reason": "Test revocation"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "revoked"


@pytest.mark.asyncio
async def test_warranty_pdf_endpoint(auth_client: AsyncClient, active_certificate, test_org, warranty_building):
    """GET /dashboard/buildings/{id}/warranty/pdf returns PDF."""
    resp = await auth_client.get(f"/api/v1/dashboard/buildings/{warranty_building.id}/warranty/pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 100


@pytest.mark.asyncio
async def test_warranty_pdf_no_cert_returns_404(auth_client: AsyncClient, test_org, warranty_building):
    """PDF endpoint returns 404 when no active certificate exists."""
    resp = await auth_client.get(f"/api/v1/dashboard/buildings/{warranty_building.id}/warranty/pdf")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_viewer_cannot_issue(
    async_session, viewer_user, warranty_building, make_auth_client, test_org
):
    """VIEWER role should be denied access to issue endpoint."""
    client = await make_auth_client(viewer_user)
    resp = await client.post(f"/api/v1/dashboard/buildings/{warranty_building.id}/warranty/issue")
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Sentinel integration test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sentinel_warranty_check_creates_notification(
    async_session, test_org, test_user, eligible_building
):
    """_run_warranty_check should auto-issue and create notification."""
    from src.services.sentinel_scheduler import _run_warranty_check

    await _run_warranty_check(async_session, test_org)
    await async_session.commit()

    # Should have issued a certificate
    certs = (await async_session.execute(
        select(WarrantyCertificate).where(
            WarrantyCertificate.building_id == eligible_building.id,
            WarrantyCertificate.status == CertificateStatus.ACTIVE.value,
        )
    )).scalars().all()
    assert len(certs) == 1

    # Should have created a notification
    notifs = (await async_session.execute(
        select(Notification).where(Notification.type == "warranty_issued")
    )).scalars().all()
    assert len(notifs) >= 1
    assert any("warranty" in (n.title or "").lower() for n in notifs)
