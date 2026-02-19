"""Tests for RBAC enforcement across protected endpoints."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.ticket import Ticket, TicketStatus


@pytest_asyncio.fixture
async def rbac_data(async_session: AsyncSession, test_org):
    """Seed minimal data needed for RBAC endpoint tests."""
    org_id = test_org.id

    building = Building(
        id=uuid.UUID("00000000-0000-4000-a000-000000000080"),
        erp_id="RBAC-001",
        address="RBAC Teststraße 1, 10115 Berlin",
        risk_score=50.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    ticket = Ticket(
        id=uuid.UUID("00000000-0000-4000-a000-000000000081"),
        building_id=building.id,
        raw_text="RBAC test ticket",
        description_clean="RBAC test ticket",
        category="MEP_PLUMBING",
        status=TicketStatus.DETECTED,
        ticket_created_at=datetime.utcnow(),
        org_id=org_id,
    )
    async_session.add(ticket)
    await async_session.commit()

    return {"building": building, "ticket": ticket}


class TestViewerBlocked:
    """Viewer should be blocked from AdminUser and ManagerUser endpoints."""

    @pytest.mark.asyncio
    async def test_viewer_blocked_from_admin_endpoint(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """POST /api/v1/dashboard/vendors requires AdminUser; viewer gets 403."""
        client = await make_auth_client(viewer_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Test Vendor"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_viewer_blocked_from_manager_endpoint_ticket_status(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """PATCH /api/v1/tickets/{id}/status requires ManagerUser; viewer gets 403."""
        client = await make_auth_client(viewer_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/tickets/{ticket_id}/status?status=assigned",
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_viewer_blocked_from_manager_endpoint_flag(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """PATCH /api/v1/briefing/{building_id}/tickets/{ticket_id}/flag requires ManagerUser."""
        client = await make_auth_client(viewer_user)
        building_id = str(rbac_data["building"].id)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/briefing/{building_id}/tickets/{ticket_id}/flag?flagged=true",
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_viewer_blocked_from_inspector_endpoint(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """POST /api/v1/inspections/json requires InspectorUser; viewer gets 403."""
        client = await make_auth_client(viewer_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.post(
            "/api/v1/inspections/json",
            json={"ticket_id": ticket_id, "notes": "test"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_viewer_can_access_get_endpoints(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """GET endpoints using CurrentUser should be accessible to viewers."""
        client = await make_auth_client(viewer_user)

        # GET /api/v1/tickets
        response = await client.get("/api/v1/tickets")
        assert response.status_code == 200

        # GET /api/v1/dashboard/summary
        response = await client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200

        # GET /api/v1/buildings
        response = await client.get("/api/v1/buildings")
        assert response.status_code == 200


class TestInspectorAccess:
    """Inspector should access InspectorUser endpoints but be blocked from ManagerUser."""

    @pytest.mark.asyncio
    async def test_inspector_can_update_ticket_status(
        self, make_auth_client, inspector_user, rbac_data
    ):
        """PATCH /api/v1/tickets/{id}/status requires CaretakerUser; inspector is allowed."""
        client = await make_auth_client(inspector_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/tickets/{ticket_id}/status?status=assigned",
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_inspector_blocked_from_admin_endpoint(
        self, make_auth_client, inspector_user, rbac_data
    ):
        """POST /api/v1/dashboard/vendors requires AdminUser; inspector gets 403."""
        client = await make_auth_client(inspector_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Test Vendor"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_inspector_can_access_inspector_endpoint(
        self, make_auth_client, inspector_user, rbac_data
    ):
        """POST /api/v1/inspections/json requires InspectorUser; inspector succeeds."""
        client = await make_auth_client(inspector_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.post(
            "/api/v1/inspections/json",
            json={"ticket_id": ticket_id, "notes": "Inspector test"},
        )
        # Should not be 403 (may be 200/201 or other non-auth error)
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_inspector_blocked_from_dispatch_create_task(
        self, make_auth_client, inspector_user, rbac_data
    ):
        """POST /api/v1/dispatch/tasks requires ManagerUser; inspector gets 403."""
        client = await make_auth_client(inspector_user)
        building_id = str(rbac_data["building"].id)
        response = await client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": building_id,
                "title": "Test task",
                "message": "Test message",
                "priority": "urgent",
            },
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_inspector_blocked_from_dispatch_create_inspector(
        self, make_auth_client, inspector_user, rbac_data
    ):
        """POST /api/v1/dispatch/inspectors requires ManagerUser; inspector gets 403."""
        client = await make_auth_client(inspector_user)
        response = await client.post(
            "/api/v1/dispatch/inspectors",
            json={"name": "New Inspector"},
        )
        assert response.status_code == 403


class TestManagerAccess:
    """Manager should access ManagerUser endpoints but be blocked from AdminUser."""

    @pytest.mark.asyncio
    async def test_manager_can_access_manager_endpoint(
        self, make_auth_client, manager_user, rbac_data
    ):
        """PATCH /api/v1/tickets/{id}/status requires ManagerUser; manager succeeds."""
        client = await make_auth_client(manager_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/tickets/{ticket_id}/status?status=assigned",
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_manager_blocked_from_admin_endpoint(
        self, make_auth_client, manager_user, rbac_data
    ):
        """POST /api/v1/dashboard/vendors requires AdminUser; manager gets 403."""
        client = await make_auth_client(manager_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Test Vendor"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_manager_can_create_dispatch_task(
        self, make_auth_client, manager_user, rbac_data
    ):
        """POST /api/v1/dispatch/tasks requires ManagerUser; manager succeeds."""
        client = await make_auth_client(manager_user)
        building_id = str(rbac_data["building"].id)
        response = await client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": building_id,
                "title": "Manager task",
                "message": "Task message",
                "priority": "urgent",
            },
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_manager_can_create_inspector(
        self, make_auth_client, manager_user, rbac_data
    ):
        """POST /api/v1/dispatch/inspectors requires ManagerUser; manager succeeds."""
        client = await make_auth_client(manager_user)
        response = await client.post(
            "/api/v1/dispatch/inspectors",
            json={"name": "New Inspector"},
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_manager_can_flag_ticket(
        self, make_auth_client, manager_user, rbac_data
    ):
        """PATCH /api/v1/briefing/{building_id}/tickets/{ticket_id}/flag requires ManagerUser."""
        client = await make_auth_client(manager_user)
        building_id = str(rbac_data["building"].id)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/briefing/{building_id}/tickets/{ticket_id}/flag?flagged=true",
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_manager_can_access_ingest_api(
        self, make_auth_client, manager_user, rbac_data
    ):
        """POST /api/v1/ingest/api requires ManagerUser; manager succeeds."""
        client = await make_auth_client(manager_user)
        response = await client.post(
            "/api/v1/ingest/api",
            json={
                "building_id": "RBAC-001",
                "description": "Test ticket via API",
                "category": "Sanitaer",
                "address": "RBAC Teststraße 1, 10115 Berlin",
            },
        )
        # Should not be 403 (may succeed or fail for other reasons)
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_manager_blocked_from_csv_ingest(
        self, make_auth_client, manager_user, rbac_data
    ):
        """POST /api/v1/ingest/csv requires AdminUser; manager gets 403."""
        client = await make_auth_client(manager_user)
        response = await client.post(
            "/api/v1/ingest/csv",
            files={"file": ("test.csv", b"header\nrow", "text/csv")},
        )
        assert response.status_code == 403


class TestAdminAccess:
    """Admin should access all endpoints."""

    @pytest.mark.asyncio
    async def test_admin_can_access_admin_endpoint(
        self, make_auth_client, test_user, rbac_data
    ):
        """POST /api/v1/dashboard/vendors requires AdminUser; admin (test_user) succeeds."""
        client = await make_auth_client(test_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Admin Vendor"},
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_admin_can_access_manager_endpoint(
        self, make_auth_client, test_user, rbac_data
    ):
        """PATCH /api/v1/tickets/{id}/status requires ManagerUser; admin succeeds."""
        client = await make_auth_client(test_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/tickets/{ticket_id}/status?status=assigned",
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_admin_can_access_inspector_endpoint(
        self, make_auth_client, test_user, rbac_data
    ):
        """POST /api/v1/inspections/json requires InspectorUser; admin succeeds."""
        client = await make_auth_client(test_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.post(
            "/api/v1/inspections/json",
            json={"ticket_id": ticket_id, "notes": "Admin test"},
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_admin_can_access_csv_ingest(
        self, make_auth_client, test_user, rbac_data, sample_immoware24_csv
    ):
        """POST /api/v1/ingest/csv requires AdminUser; admin succeeds."""
        client = await make_auth_client(test_user)
        response = await client.post(
            "/api/v1/ingest/csv",
            files={"file": ("test.csv", sample_immoware24_csv, "text/csv")},
        )
        assert response.status_code != 403


class TestForbiddenResponseBody:
    """403 responses should contain the expected error message."""

    @pytest.mark.asyncio
    async def test_403_contains_insufficient_permissions(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """403 response body should contain 'Insufficient permissions'."""
        client = await make_auth_client(viewer_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Test Vendor"},
        )
        assert response.status_code == 403
        data = response.json()
        assert "Insufficient permissions" in data["detail"]

    @pytest.mark.asyncio
    async def test_403_contains_required_role(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """403 response body should mention the required role."""
        client = await make_auth_client(viewer_user)
        response = await client.post(
            "/api/v1/dashboard/vendors",
            json={"name": "Test Vendor"},
        )
        assert response.status_code == 403
        data = response.json()
        assert "admin" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_403_for_caretaker_endpoint_mentions_caretaker_role(
        self, make_auth_client, viewer_user, rbac_data
    ):
        """403 from CaretakerUser endpoint should mention caretaker role."""
        client = await make_auth_client(viewer_user)
        ticket_id = str(rbac_data["ticket"].id)
        response = await client.patch(
            f"/api/v1/tickets/{ticket_id}/status?status=assigned",
        )
        assert response.status_code == 403
        data = response.json()
        assert "caretaker" in data["detail"].lower()
