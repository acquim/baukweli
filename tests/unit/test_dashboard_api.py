"""Tests for dashboard API endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.vendor import Vendor

NOW = datetime.utcnow()


def days_ago(n: int) -> datetime:
    return NOW - timedelta(days=n)


@pytest_asyncio.fixture
async def seeded_session(async_session: AsyncSession, test_org):
    """Seed the test DB with dashboard test data."""
    org_id = test_org.id

    # Create vendors (no specializations — ARRAY not supported in SQLite)
    vendor_mold = Vendor(
        id=uuid.uuid4(),
        name="SchimmelEx Sanierung",
        contact_email="einsatz@schimmelex.de",
        org_id=org_id,
    )
    vendor_plumbing = Vendor(
        id=uuid.uuid4(),
        name="Rohrfrei GmbH",
        contact_email="service@rohrfrei.de",
        org_id=org_id,
    )
    async_session.add_all([vendor_mold, vendor_plumbing])
    await async_session.flush()

    # Create buildings
    building1 = Building(
        erp_id="TEST-001",
        address="Teststraße 1, 10115 Berlin",
        risk_score=75.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    building2 = Building(
        erp_id="TEST-002",
        address="Teststraße 2, 10115 Berlin",
        risk_score=30.0,
        latitude=52.51,
        longitude=13.41,
        org_id=org_id,
    )
    async_session.add_all([building1, building2])
    await async_session.flush()

    # Create ticket_mold2 first so we can reference its ID in ghost_related_ids
    ticket_mold2 = Ticket(
        building_id=building1.id,
        raw_text="Schimmel an Decke",
        description_clean="Schimmel an Decke",
        category="LEGAL_MOLD",
        status=TicketStatus.DETECTED,
        is_ghost=True,
        vendor_id=vendor_mold.id,
        ticket_created_at=days_ago(30),
        org_id=org_id,
    )
    async_session.add(ticket_mold2)
    await async_session.flush()

    # Create tickets for building1
    ticket_mold1 = Ticket(
        building_id=building1.id,
        raw_text="Schimmel im Bad",
        description_clean="Schimmel im Bad",
        category="LEGAL_MOLD",
        status=TicketStatus.ASSIGNED,
        is_ghost=True,
        human_flagged=True,
        vendor_id=vendor_mold.id,
        ghost_related_ids=[str(ticket_mold2.id)],
        ticket_created_at=days_ago(5),
        org_id=org_id,
    )
    ticket_heating = Ticket(
        building_id=building1.id,
        raw_text="Heizung defekt",
        description_clean="Heizung defekt",
        category="MEP_HEATING",
        status=TicketStatus.RESOLVED,
        vendor_id=vendor_plumbing.id,
        ticket_created_at=days_ago(20),
        org_id=org_id,
    )
    # Ticket for building2
    ticket_plumbing = Ticket(
        building_id=building2.id,
        raw_text="Rohrbruch",
        description_clean="Rohrbruch im Bad",
        category="MEP_PLUMBING",
        status=TicketStatus.ASSIGNED,
        is_ghost=True,
        vendor_id=vendor_plumbing.id,
        ticket_created_at=days_ago(3),
        org_id=org_id,
    )
    async_session.add_all([ticket_mold1, ticket_heating, ticket_plumbing])
    await async_session.flush()

    # Create inspection with moisture reading + estimated cost for ticket_mold1
    # Note: photo_urls uses ARRAY(String) which isn't supported in SQLite,
    # so we test evidence completeness via has_inspection + has_moisture_reading only
    inspection_mold = Inspection(
        ticket_id=ticket_mold1.id,
        inspector_id=uuid.uuid4(),
        notes="Feuchtigkeitsmessung durchgeführt",
        metadata_={"moisture_level": "critical", "severity": "high", "estimated_cost": 1500},
        org_id=org_id,
    )
    # Inspection without moisture for ticket_mold2 (no moisture reading, no photos)
    inspection_mold2 = Inspection(
        ticket_id=ticket_mold2.id,
        inspector_id=uuid.uuid4(),
        notes="Sichtprüfung durchgeführt",
        metadata_={"severity": "medium"},
        org_id=org_id,
    )
    async_session.add_all([inspection_mold, inspection_mold2])
    await async_session.commit()

    return {
        "building1": building1,
        "building2": building2,
        "vendor_mold": vendor_mold,
        "vendor_plumbing": vendor_plumbing,
        "ticket_mold1": ticket_mold1,
        "ticket_mold2": ticket_mold2,
        "ticket_heating": ticket_heating,
        "ticket_plumbing": ticket_plumbing,
    }


class TestDashboardSummary:
    """Tests for GET /api/v1/dashboard/summary."""

    @pytest.mark.asyncio
    async def test_summary_returns_kpis(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200
        data = response.json()

        assert data["total_buildings"] == 2
        assert data["total_tickets"] == 4
        # 3 open (mold1 assigned, mold2 detected, plumbing assigned); heating is resolved
        assert data["open_tickets"] == 3
        assert data["ghost_tickets"] == 3  # mold1, mold2, plumbing

    @pytest.mark.asyncio
    async def test_summary_status_breakdown(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/summary")
        data = response.json()
        status = data["tickets_by_status"]

        assert status["detected"] == 1
        assert status["assigned"] == 2
        assert status["resolved"] == 1

    @pytest.mark.asyncio
    async def test_summary_category_breakdown(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/summary")
        data = response.json()
        categories = {c["category"]: c for c in data["tickets_by_category"]}

        assert categories["LEGAL_MOLD"]["count"] == 2
        assert categories["LEGAL_MOLD"]["ghost_count"] == 2
        assert categories["MEP_HEATING"]["count"] == 1
        assert categories["MEP_HEATING"]["ghost_count"] == 0
        assert categories["MEP_PLUMBING"]["count"] == 1
        assert categories["MEP_PLUMBING"]["ghost_count"] == 1

    @pytest.mark.asyncio
    async def test_summary_risk_metrics(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/summary")
        data = response.json()

        assert data["avg_risk_score"] == 52.5  # (75 + 30) / 2
        assert data["high_risk_building_count"] == 1  # only building1 > 60


class TestDashboardMap:
    """Tests for GET /api/v1/dashboard/map."""

    @pytest.mark.asyncio
    async def test_map_returns_buildings_with_coords(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/map")
        assert response.status_code == 200
        data = response.json()

        assert len(data["buildings"]) == 2
        b1 = next(b for b in data["buildings"] if b["erp_id"] == "TEST-001")
        assert b1["latitude"] == 52.52
        assert b1["longitude"] == 13.405
        assert b1["risk_score"] == 75.0
        # building1 has inspections -> last_inspection_date should be non-null
        assert b1["last_inspection_date"] is not None

        b2 = next(b for b in data["buildings"] if b["erp_id"] == "TEST-002")
        # building2 has no inspections -> last_inspection_date should be null
        assert b2["last_inspection_date"] is None

    @pytest.mark.asyncio
    async def test_map_ticket_counts(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/map")
        data = response.json()

        b1 = next(b for b in data["buildings"] if b["erp_id"] == "TEST-001")
        # building1 has 2 open tickets (mold1, mold2), heating is resolved
        assert b1["open_ticket_count"] == 2
        assert b1["ghost_ticket_count"] == 2


class TestLiabilityShield:
    """Tests for GET /api/v1/dashboard/liability-shield."""

    @pytest.mark.asyncio
    async def test_liability_returns_mold_cases(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/liability-shield")
        assert response.status_code == 200
        data = response.json()

        assert data["total_cases"] == 2  # 2 LEGAL_MOLD tickets

    @pytest.mark.asyncio
    async def test_liability_evidence_completeness(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/liability-shield")
        data = response.json()

        # Find ticket_mold1 case (has inspection + moisture, no photos in SQLite)
        case1 = next(c for c in data["cases"] if c["description"] == "Schimmel im Bad")
        assert case1["has_inspection"] is True
        assert case1["has_moisture_reading"] is True
        # photos can't be tested with SQLite (ARRAY not supported at runtime)
        assert case1["evidence_completion_pct"] == pytest.approx(66.7, abs=0.1)

        # Find ticket_mold2 case (has inspection, no moisture, no photos)
        case2 = next(c for c in data["cases"] if c["description"] == "Schimmel an Decke")
        assert case2["has_inspection"] is True
        assert case2["has_moisture_reading"] is False
        assert case2["has_photos"] is False
        assert case2["evidence_completion_pct"] == pytest.approx(33.3, abs=0.1)


class TestVendorAccountability:
    """Tests for GET /api/v1/dashboard/vendor-accountability."""

    @pytest.mark.asyncio
    async def test_vendor_accountability_returns_stats(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        assert response.status_code == 200
        data = response.json()

        assert len(data["vendors"]) == 2

    @pytest.mark.asyncio
    async def test_vendor_ghost_rates(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        mold_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "SchimmelEx Sanierung")
        assert mold_vendor["total_tickets"] == 2
        assert mold_vendor["ghost_count"] == 2
        assert mold_vendor["ghost_rate_pct"] == 100.0

        plumbing_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "Rohrfrei GmbH")
        assert plumbing_vendor["total_tickets"] == 2
        assert plumbing_vendor["ghost_count"] == 1
        assert plumbing_vendor["ghost_rate_pct"] == 50.0

    @pytest.mark.asyncio
    async def test_vendor_sorted_by_ghost_rate_desc(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        # SchimmelEx (100%) should be first, Rohrfrei (50%) second
        assert data["vendors"][0]["vendor_name"] == "SchimmelEx Sanierung"
        assert data["vendors"][1]["vendor_name"] == "Rohrfrei GmbH"


class TestRiskTrend:
    """Tests for GET /api/v1/dashboard/risk-trend."""

    @pytest.mark.asyncio
    async def test_risk_trend_returns_data(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/risk-trend")
        assert response.status_code == 200
        data = response.json()

        assert "trend" in data
        assert isinstance(data["trend"], list)
        assert len(data["trend"]) >= 1

    @pytest.mark.asyncio
    async def test_risk_trend_point_structure(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/risk-trend")
        data = response.json()
        point = data["trend"][0]

        assert "month" in point
        assert "new_tickets" in point
        assert "ghost_tickets" in point
        assert "avg_risk" in point

    @pytest.mark.asyncio
    async def test_risk_trend_totals(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/risk-trend")
        data = response.json()

        total_new = sum(p["new_tickets"] for p in data["trend"])
        total_ghost = sum(p["ghost_tickets"] for p in data["trend"])
        assert total_new == 4  # 4 total tickets
        assert total_ghost == 3  # mold1, mold2, plumbing are ghost


class TestVendorCRUD:
    """Tests for vendor CRUD endpoints."""

    @pytest.mark.asyncio
    async def test_list_vendors(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendors")
        assert response.status_code == 200
        data = response.json()

        assert len(data["vendors"]) == 2

    @pytest.mark.asyncio
    async def test_create_vendor(self, auth_client, seeded_session):
        response = await auth_client.post(
            "/api/v1/dashboard/vendors",
            json={
                "name": "Neuer Handwerker GmbH",
                "contact_email": "info@neuer.de",
                "phone": "+49 30 1234567",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Neuer Handwerker GmbH"
        assert data["contact_email"] == "info@neuer.de"

    @pytest.mark.asyncio
    async def test_create_duplicate_vendor_fails(self, auth_client, seeded_session):
        response = await auth_client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "SchimmelEx Sanierung"},
        )
        assert response.status_code == 409


class TestLiabilityShieldFiltered:
    """Tests for GET /api/v1/dashboard/liability-shield with vendor_id filter."""

    @pytest.mark.asyncio
    async def test_filter_by_mold_vendor_returns_mold_cases(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(f"/api/v1/dashboard/liability-shield?vendor_id={vendor_id}")
        assert response.status_code == 200
        data = response.json()

        # Both LEGAL_MOLD tickets belong to vendor_mold
        assert data["total_cases"] == 2

    @pytest.mark.asyncio
    async def test_filter_by_plumbing_vendor_returns_zero(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_plumbing"].id)
        response = await auth_client.get(f"/api/v1/dashboard/liability-shield?vendor_id={vendor_id}")
        assert response.status_code == 200
        data = response.json()

        # Plumbing vendor has no LEGAL_MOLD tickets
        assert data["total_cases"] == 0

    @pytest.mark.asyncio
    async def test_no_filter_returns_all(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/liability-shield")
        assert response.status_code == 200
        data = response.json()

        assert data["total_cases"] == 2


class TestLiabilityShieldBuildingFilter:
    """Tests for GET /api/v1/dashboard/liability-shield with building_id filter."""

    @pytest.mark.asyncio
    async def test_filter_by_building_returns_only_building_cases(self, auth_client, seeded_session):
        building_id = str(seeded_session["building1"].id)
        response = await auth_client.get(f"/api/v1/dashboard/liability-shield?building_id={building_id}")
        assert response.status_code == 200
        data = response.json()

        # building1 has 2 LEGAL_MOLD tickets
        assert data["total_cases"] == 2
        for case in data["cases"]:
            assert case["building_id"] == building_id

    @pytest.mark.asyncio
    async def test_filter_by_building_with_no_mold_returns_zero(self, auth_client, seeded_session):
        building_id = str(seeded_session["building2"].id)
        response = await auth_client.get(f"/api/v1/dashboard/liability-shield?building_id={building_id}")
        assert response.status_code == 200
        data = response.json()

        # building2 has no LEGAL_MOLD tickets
        assert data["total_cases"] == 0

    @pytest.mark.asyncio
    async def test_filter_by_building_and_vendor_combined(self, auth_client, seeded_session):
        building_id = str(seeded_session["building1"].id)
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(
            f"/api/v1/dashboard/liability-shield?building_id={building_id}&vendor_id={vendor_id}"
        )
        assert response.status_code == 200
        data = response.json()

        # building1 + vendor_mold -> 2 LEGAL_MOLD tickets
        assert data["total_cases"] == 2


class TestVendorAccountabilityEnhanced:
    """Tests for enhanced vendor accountability with ghost cost + portfolio avg."""

    @pytest.mark.asyncio
    async def test_portfolio_avg_ghost_rate(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        # 3 ghost tickets out of 4 total = 75.0%
        assert data["portfolio_avg_ghost_rate"] == 75.0

    @pytest.mark.asyncio
    async def test_estimated_ghost_cost(self, auth_client, seeded_session):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        data = response.json()

        mold_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "SchimmelEx Sanierung")
        # ticket_mold1 is ghost with inspection estimated_cost=1500
        assert mold_vendor["estimated_ghost_cost"] == 1500.0

        plumbing_vendor = next(v for v in data["vendors"] if v["vendor_name"] == "Rohrfrei GmbH")
        # plumbing ghost ticket has no inspection -> None
        assert plumbing_vendor["estimated_ghost_cost"] is None


class TestVendorDeepDive:
    """Tests for GET /api/v1/dashboard/vendors/{vendor_id}/deep-dive."""

    @pytest.mark.asyncio
    async def test_deep_dive_returns_data(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor_id}/deep-dive")
        assert response.status_code == 200
        data = response.json()

        assert data["vendor_name"] == "SchimmelEx Sanierung"
        assert data["total_tickets"] == 2
        assert data["ghost_count"] == 2
        assert data["ghost_rate_pct"] == 100.0

    @pytest.mark.asyncio
    async def test_deep_dive_404_for_missing_vendor(self, auth_client, seeded_session):
        fake_id = str(uuid.uuid4())
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{fake_id}/deep-dive")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_deep_dive_recurrence_gap(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor_id}/deep-dive")
        data = response.json()

        # ticket_mold1 (5 days ago) references ticket_mold2 (30 days ago) -> gap = 25 days
        assert data["avg_recurrence_gap_days"] == 25.0

    @pytest.mark.asyncio
    async def test_deep_dive_ghost_cost(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor_id}/deep-dive")
        data = response.json()

        assert data["estimated_ghost_cost"] == 1500.0

    @pytest.mark.asyncio
    async def test_deep_dive_alternative_vendors(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_mold"].id)
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor_id}/deep-dive")
        data = response.json()

        # Rohrfrei has no LEGAL_MOLD tickets -> no shared categories -> empty alternatives
        assert isinstance(data["alternative_vendors"], list)

    @pytest.mark.asyncio
    async def test_deep_dive_category_strengths(self, auth_client, seeded_session):
        vendor_id = str(seeded_session["vendor_plumbing"].id)
        response = await auth_client.get(f"/api/v1/dashboard/vendors/{vendor_id}/deep-dive")
        data = response.json()

        # Rohrfrei: MEP_HEATING has 0 ghosts -> strength; MEP_PLUMBING has 1 ghost -> not strength
        strength_cats = [s["category"] for s in data["category_strengths"]]
        assert "MEP_HEATING" in strength_cats
        assert "MEP_PLUMBING" not in strength_cats


class TestDashboardEmpty:
    """Tests for dashboard endpoints with empty database."""

    @pytest.mark.asyncio
    async def test_summary_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["total_buildings"] == 0
        assert data["total_tickets"] == 0

    @pytest.mark.asyncio
    async def test_map_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dashboard/map")
        assert response.status_code == 200
        assert response.json()["buildings"] == []

    @pytest.mark.asyncio
    async def test_liability_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dashboard/liability-shield")
        assert response.status_code == 200
        data = response.json()
        assert data["total_cases"] == 0
        assert data["avg_evidence_completion"] == 0.0

    @pytest.mark.asyncio
    async def test_vendor_accountability_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dashboard/vendor-accountability")
        assert response.status_code == 200
        assert response.json()["vendors"] == []

    @pytest.mark.asyncio
    async def test_risk_trend_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dashboard/risk-trend")
        assert response.status_code == 200
        assert response.json()["trend"] == []
