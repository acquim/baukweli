"""Tests for dispatch API endpoints."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.dispatch_task import DispatchTask, TaskPriority, TaskStatus
from src.models.inspector import Inspector
from src.models.user import User, UserRole

NOW = datetime.utcnow()


@pytest_asyncio.fixture
async def dispatch_session(async_session: AsyncSession, test_org):
    """Seed the test DB with dispatch test data."""
    org_id = test_org.id

    # Create building
    building = Building(
        id=uuid.uuid4(),
        erp_id="DISP-001",
        address="Bachstraße 22, 10115 Berlin",
        risk_score=55.0,
        latitude=52.52,
        longitude=13.405,
        org_id=org_id,
    )
    async_session.add(building)
    await async_session.flush()

    # Create inspector (legacy, for inspector CRUD tests)
    inspector = Inspector(
        id=uuid.uuid4(),
        name="Hans Müller",
        phone="+49 170 1234567",
        email="hans@example.de",
        org_id=org_id,
    )
    async_session.add(inspector)
    await async_session.flush()

    # Create caretaker user (for dispatch task assignment)
    caretaker = User(
        id=uuid.uuid4(),
        auth0_sub=f"auth0|caretaker_{uuid.uuid4().hex[:8]}",
        email="hans@example.de",
        name="Hans Müller",
        role=UserRole.CARETAKER,
        org_id=org_id,
        is_active=True,
    )
    async_session.add(caretaker)
    await async_session.flush()

    # Create a pending dispatch task assigned to the caretaker user
    task_pending = DispatchTask(
        id=uuid.uuid4(),
        building_id=building.id,
        assigned_to=caretaker.id,
        title="Safety walk needed",
        message="Urgent: Please complete the safety walk for Bachstraße 22.",
        priority=TaskPriority.URGENT,
        status=TaskStatus.PENDING,
        org_id=org_id,
    )
    async_session.add(task_pending)
    await async_session.flush()

    await async_session.commit()

    return {
        "building": building,
        "inspector": inspector,
        "caretaker": caretaker,
        "task_pending": task_pending,
    }


class TestInspectorCRUD:
    """Tests for inspector endpoints."""

    @pytest.mark.asyncio
    async def test_create_inspector(self, auth_client):
        response = await auth_client.post(
            "/api/v1/dispatch/inspectors",
            json={
                "name": "Anna Schmidt",
                "phone": "+49 171 9876543",
                "email": "anna@example.de",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Anna Schmidt"
        assert data["phone"] == "+49 171 9876543"
        assert data["email"] == "anna@example.de"
        assert "id" in data

    @pytest.mark.asyncio
    async def test_create_inspector_minimal(self, auth_client):
        response = await auth_client.post(
            "/api/v1/dispatch/inspectors",
            json={"name": "Minimal Inspector"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Minimal Inspector"
        assert data["phone"] is None
        assert data["email"] is None

    @pytest.mark.asyncio
    async def test_list_inspectors(self, auth_client, dispatch_session):
        response = await auth_client.get("/api/v1/dispatch/inspectors")
        assert response.status_code == 200
        data = response.json()
        assert len(data["inspectors"]) >= 1
        names = [i["name"] for i in data["inspectors"]]
        assert "Hans Müller" in names

    @pytest.mark.asyncio
    async def test_list_inspectors_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dispatch/inspectors")
        assert response.status_code == 200
        assert response.json()["inspectors"] == []


class TestDispatchTaskCreate:
    """Tests for POST /api/v1/dispatch/tasks."""

    @pytest.mark.asyncio
    async def test_create_task_with_caretaker(self, auth_client, dispatch_session):
        building_id = str(dispatch_session["building"].id)
        caretaker_id = str(dispatch_session["caretaker"].id)

        response = await auth_client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": building_id,
                "assigned_to": caretaker_id,
                "title": "Inspect plumbing",
                "message": "Please check the plumbing in unit 3A.",
                "priority": "normal",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Inspect plumbing"
        assert data["building_address"] == "Bachstraße 22, 10115 Berlin"
        assert data["inspector_name"] == "Hans Müller"
        assert data["priority"] == "normal"
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_create_task_unassigned(self, auth_client, dispatch_session):
        building_id = str(dispatch_session["building"].id)

        response = await auth_client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": building_id,
                "title": "General walkthrough",
                "message": "Building needs a general walkthrough.",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["assigned_to"] is None
        assert data["inspector_name"] is None
        assert data["priority"] == "urgent"  # default

    @pytest.mark.asyncio
    async def test_create_task_invalid_building(self, auth_client):
        fake_id = str(uuid.uuid4())
        response = await auth_client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": fake_id,
                "title": "Test",
                "message": "Test message",
            },
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_create_task_invalid_caretaker(self, auth_client, dispatch_session):
        building_id = str(dispatch_session["building"].id)
        fake_id = str(uuid.uuid4())

        response = await auth_client.post(
            "/api/v1/dispatch/tasks",
            json={
                "building_id": building_id,
                "assigned_to": fake_id,
                "title": "Test",
                "message": "Test message",
            },
        )
        assert response.status_code == 404


class TestDispatchTaskList:
    """Tests for GET /api/v1/dispatch/tasks."""

    @pytest.mark.asyncio
    async def test_list_tasks(self, auth_client, dispatch_session):
        response = await auth_client.get("/api/v1/dispatch/tasks")
        assert response.status_code == 200
        data = response.json()
        assert len(data["tasks"]) >= 1

    @pytest.mark.asyncio
    async def test_list_tasks_filter_by_building(self, auth_client, dispatch_session):
        building_id = str(dispatch_session["building"].id)
        response = await auth_client.get(f"/api/v1/dispatch/tasks?building_id={building_id}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["tasks"]) >= 1
        for task in data["tasks"]:
            assert task["building_id"] == building_id

    @pytest.mark.asyncio
    async def test_list_tasks_filter_by_status(self, auth_client, dispatch_session):
        response = await auth_client.get("/api/v1/dispatch/tasks?status=pending")
        assert response.status_code == 200
        data = response.json()
        for task in data["tasks"]:
            assert task["status"] == "pending"

    @pytest.mark.asyncio
    async def test_list_tasks_filter_by_assigned_to(self, auth_client, dispatch_session):
        caretaker_id = str(dispatch_session["caretaker"].id)
        response = await auth_client.get(f"/api/v1/dispatch/tasks?assigned_to={caretaker_id}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["tasks"]) >= 1

    @pytest.mark.asyncio
    async def test_list_tasks_empty(self, auth_client):
        response = await auth_client.get("/api/v1/dispatch/tasks")
        assert response.status_code == 200
        assert response.json()["tasks"] == []


class TestDispatchTaskGet:
    """Tests for GET /api/v1/dispatch/tasks/{task_id}."""

    @pytest.mark.asyncio
    async def test_get_task(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.get(f"/api/v1/dispatch/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Safety walk needed"
        assert data["building_address"] == "Bachstraße 22, 10115 Berlin"

    @pytest.mark.asyncio
    async def test_get_task_404(self, auth_client):
        fake_id = str(uuid.uuid4())
        response = await auth_client.get(f"/api/v1/dispatch/tasks/{fake_id}")
        assert response.status_code == 404


class TestDispatchTaskAcknowledge:
    """Tests for PATCH /api/v1/dispatch/tasks/{task_id}/acknowledge."""

    @pytest.mark.asyncio
    async def test_acknowledge_pending_task(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.patch(f"/api/v1/dispatch/tasks/{task_id}/acknowledge")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "acknowledged"
        assert data["acknowledged_at"] is not None

    @pytest.mark.asyncio
    async def test_acknowledge_non_pending_task_fails(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)

        # First acknowledge
        await auth_client.patch(f"/api/v1/dispatch/tasks/{task_id}/acknowledge")

        # Try to acknowledge again
        response = await auth_client.patch(f"/api/v1/dispatch/tasks/{task_id}/acknowledge")
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_acknowledge_404(self, auth_client):
        fake_id = str(uuid.uuid4())
        response = await auth_client.patch(f"/api/v1/dispatch/tasks/{fake_id}/acknowledge")
        assert response.status_code == 404


class TestDispatchTaskStatusUpdate:
    """Tests for PATCH /api/v1/dispatch/tasks/{task_id}/status."""

    @pytest.mark.asyncio
    async def test_update_status_to_in_progress(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.patch(
            f"/api/v1/dispatch/tasks/{task_id}/status",
            json={"status": "in_progress"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

    @pytest.mark.asyncio
    async def test_update_status_to_completed(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.patch(
            f"/api/v1/dispatch/tasks/{task_id}/status",
            json={"status": "completed"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert data["completed_at"] is not None

    @pytest.mark.asyncio
    async def test_update_status_to_cancelled(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.patch(
            f"/api/v1/dispatch/tasks/{task_id}/status",
            json={"status": "cancelled"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "cancelled"

    @pytest.mark.asyncio
    async def test_update_status_invalid(self, auth_client, dispatch_session):
        task_id = str(dispatch_session["task_pending"].id)
        response = await auth_client.patch(
            f"/api/v1/dispatch/tasks/{task_id}/status",
            json={"status": "invalid_status"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_update_status_404(self, auth_client):
        fake_id = str(uuid.uuid4())
        response = await auth_client.patch(
            f"/api/v1/dispatch/tasks/{fake_id}/status",
            json={"status": "completed"},
        )
        assert response.status_code == 404
