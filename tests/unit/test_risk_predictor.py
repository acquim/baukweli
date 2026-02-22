"""Tests for predictive risk scoring service and endpoint."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.services.risk_predictor import predict_building_risk, predict_portfolio_risk, _compute_trajectory


# --- Unit tests ---

def test_trajectory_rising():
    assert _compute_trajectory(5.0, 2.0) == "rising"


def test_trajectory_declining():
    assert _compute_trajectory(2.0, 5.0) == "declining"


def test_trajectory_stable():
    assert _compute_trajectory(3.0, 3.0) == "stable"


def test_trajectory_from_zero():
    assert _compute_trajectory(5.0, 0.0) == "rising"


def test_trajectory_both_zero():
    assert _compute_trajectory(0.0, 0.0) == "stable"


# --- Integration tests ---


@pytest_asyncio.fixture
async def risk_data(async_session: AsyncSession, test_org):
    """Create buildings and tickets for risk prediction."""
    now = datetime.utcnow()

    b1 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b20"),
        erp_id="B-RISK-001",
        address="Risk Test St 1",
        org_id=test_org.id,
    )
    b2 = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000b21"),
        erp_id="B-RISK-002",
        address="Risk Test St 2",
        org_id=test_org.id,
    )
    async_session.add(b1)
    async_session.add(b2)
    await async_session.flush()

    # Building 1: many recent tickets, some ghosts → high risk
    for i in range(8):
        t = Ticket(
            building_id=b1.id,
            raw_text=f"Risk ticket {i}",
            description_clean=f"Risk ticket {i}",
            category="LEGAL_MOLD" if i < 4 else "MEP_PLUMBING",
            status=TicketStatus.DETECTED,
            is_ghost=i < 3,  # 3 ghosts
            ticket_created_at=now - timedelta(days=i * 10),
            org_id=test_org.id,
        )
        async_session.add(t)

    # Building 2: no tickets → neutral
    await async_session.flush()
    return {"b1": b1, "b2": b2}


@pytest.mark.asyncio
async def test_predict_building_with_data(async_session, test_org, risk_data):
    result = await predict_building_risk(async_session, risk_data["b1"].id)
    assert result["predicted_risk"] > 0
    assert result["trajectory"] in ("rising", "stable", "declining")
    assert 0 <= result["confidence"] <= 1.0


@pytest.mark.asyncio
async def test_predict_building_empty(async_session, test_org, risk_data):
    result = await predict_building_risk(async_session, risk_data["b2"].id)
    assert result["predicted_risk"] == 0.0
    assert result["trajectory"] == "stable"
    assert result["confidence"] == 0.0


@pytest.mark.asyncio
async def test_predict_portfolio(async_session, test_org, risk_data):
    result = await predict_portfolio_risk(async_session, test_org.id)
    assert len(result["buildings"]) == 2
    assert "portfolio_avg_predicted_risk" in result
    assert "buildings_rising" in result


@pytest.mark.asyncio
async def test_risk_prediction_endpoint(auth_client: AsyncClient, risk_data):
    resp = await auth_client.get("/api/v1/dashboard/risk-prediction")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["buildings"]) == 2
    assert "portfolio_avg_predicted_risk" in data


@pytest.mark.asyncio
async def test_risk_prediction_viewer_forbidden(
    async_session, test_org, viewer_user, make_auth_client, risk_data
):
    client = await make_auth_client(viewer_user)
    resp = await client.get("/api/v1/dashboard/risk-prediction")
    assert resp.status_code == 403
