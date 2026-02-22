"""Dispatch API endpoints for task management and inspector CRUD."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.dispatch import (
    BuildingAssignmentUpdate,
    CaretakerInfo,
    CaretakerListResponse,
    DispatchTaskCreate,
    DispatchTaskListResponse,
    DispatchTaskResponse,
    DispatchTaskStatusUpdate,
    InspectorCreate,
    InspectorListResponse,
    InspectorResponse,
)
from src.core.auth import CaretakerUser, PMUser, ScopedOrg, require_tenant_user
from src.core.database import get_async_session
from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.dispatch_task import DispatchTask, TaskPriority, TaskStatus
from src.models.inspector import Inspector
from src.models.ticket import Ticket
from src.models.user import User, UserRole
from src.models.vendor import Vendor
from src.services.push_notification import send_push_notification

# Roles eligible for task assignment
_ASSIGNABLE_ROLES = [UserRole.CARETAKER, UserRole.INSPECTOR]

router = APIRouter(prefix="/dispatch", tags=["dispatch"])


# --- Inspector endpoints ---


@router.get("/inspectors", response_model=InspectorListResponse)
async def list_inspectors(
    scope: ScopedOrg,
    building_id: UUID | None = None,
    session: AsyncSession = Depends(get_async_session),
):
    """List inspectors in the current org.

    The building_id parameter is accepted for backward compatibility
    but building assignments now use caretaker users (see /dispatch/caretakers).
    """
    result = await session.execute(
        select(Inspector)
        .where(*scope.filter_for(Inspector))
        .order_by(Inspector.name)
    )
    inspectors = result.scalars().all()
    return InspectorListResponse(
        inspectors=[InspectorResponse.model_validate(i) for i in inspectors]
    )


@router.post("/inspectors", response_model=InspectorResponse, status_code=201)
async def create_inspector(
    request: InspectorCreate,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new inspector."""
    require_tenant_user(current_user)
    inspector = Inspector(
        name=request.name,
        phone=request.phone,
        email=request.email,
        org_id=current_user.org_id,
    )
    session.add(inspector)
    await session.flush()
    return InspectorResponse.model_validate(inspector)


# --- Caretaker endpoints (users with caretaker role) ---


@router.get("/caretakers", response_model=CaretakerListResponse)
async def list_caretakers(
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """List users with caretaker role in the current org."""
    result = await session.execute(
        select(User)
        .where(
            *scope.filter_for(User),
            User.role.in_([UserRole.CARETAKER, UserRole.INSPECTOR]),
            User.is_active == True,  # noqa: E712
        )
        .order_by(User.name)
    )
    users = result.scalars().all()
    return CaretakerListResponse(
        caretakers=[
            CaretakerInfo(id=u.id, name=u.name or u.email, email=u.email)
            for u in users
        ]
    )


# --- Building Assignment endpoints ---


@router.get("/buildings/{building_id}/caretakers", response_model=CaretakerListResponse)
async def get_building_caretakers(
    building_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Get caretaker users assigned to a building."""
    result = await session.execute(
        select(User)
        .join(BuildingAssignment, BuildingAssignment.user_id == User.id)
        .where(
            BuildingAssignment.building_id == building_id,
            *scope.filter_for(BuildingAssignment),
        )
        .order_by(User.name)
    )
    users = result.scalars().all()

    return CaretakerListResponse(
        caretakers=[
            CaretakerInfo(id=u.id, name=u.name or u.email, email=u.email)
            for u in users
        ]
    )


@router.put("/buildings/{building_id}/caretakers", response_model=CaretakerListResponse)
async def set_building_caretakers(
    building_id: UUID,
    request: BuildingAssignmentUpdate,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Set assigned caretakers for a building (replaces existing assignments)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    # Validate building exists and belongs to org
    result = await session.execute(
        select(Building).where(Building.id == building_id, Building.org_id == org_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Building not found")

    # Validate all user IDs belong to org and have caretaker role
    if request.user_ids:
        result = await session.execute(
            select(User.id).where(
                User.id.in_(request.user_ids),
                User.org_id == org_id,
                User.role.in_([UserRole.CARETAKER, UserRole.INSPECTOR]),
                User.is_active == True,  # noqa: E712
            )
        )
        valid_ids = set(result.scalars().all())
        invalid = set(request.user_ids) - valid_ids
        if invalid:
            raise HTTPException(
                status_code=404,
                detail=f"Caretaker(s) not found: {[str(i) for i in invalid]}",
            )

    # Delete existing assignments
    existing = await session.execute(
        select(BuildingAssignment).where(
            BuildingAssignment.building_id == building_id,
            BuildingAssignment.org_id == org_id,
        )
    )
    for assignment in existing.scalars().all():
        await session.delete(assignment)
    await session.flush()

    # Create new assignments
    for user_id in request.user_ids:
        session.add(
            BuildingAssignment(
                building_id=building_id,
                user_id=user_id,
                org_id=org_id,
            )
        )

    await session.flush()

    # Return the newly assigned caretakers
    result = await session.execute(
        select(User)
        .where(User.id.in_(request.user_ids))
        .order_by(User.name)
    )
    users = result.scalars().all()

    return CaretakerListResponse(
        caretakers=[
            CaretakerInfo(id=u.id, name=u.name or u.email, email=u.email)
            for u in users
        ]
    )


# --- Dispatch Task endpoints ---


def _task_to_response(task: DispatchTask, vendor_warnings: list[str] | None = None) -> DispatchTaskResponse:
    """Convert a DispatchTask ORM object to a response schema."""
    assignee = task.assigned_user
    return DispatchTaskResponse(
        id=task.id,
        building_id=task.building_id,
        building_address=task.building.address if task.building else "Unknown",
        assigned_to=task.assigned_to,
        inspector_name=assignee.name or assignee.email if assignee else None,
        title=task.title,
        message=task.message,
        priority=task.priority.value,
        status=task.status.value,
        ticket_ids=task.ticket_ids,
        vendor_warnings=vendor_warnings,
        acknowledged_at=task.acknowledged_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.post("/tasks", response_model=DispatchTaskResponse, status_code=201)
async def create_dispatch_task(
    request: DispatchTaskCreate,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a dispatch task (PM sends from Quick Task modal)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    # Validate building exists and belongs to org
    result = await session.execute(
        select(Building).where(Building.id == request.building_id, Building.org_id == org_id)
    )
    building = result.scalar_one_or_none()
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Validate assigned user exists and has caretaker/inspector role
    assignee = None
    if request.assigned_to:
        result = await session.execute(
            select(User).where(
                User.id == request.assigned_to,
                User.org_id == org_id,
                User.role.in_(_ASSIGNABLE_ROLES),
                User.is_active == True,  # noqa: E712
            )
        )
        assignee = result.scalar_one_or_none()
        if not assignee:
            raise HTTPException(status_code=404, detail="Caretaker not found")

    # Validate priority
    try:
        priority = TaskPriority(request.priority)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid priority: {request.priority}. Must be 'urgent' or 'normal'.",
        )

    # Check for blocked vendor warnings on referenced tickets
    vendor_warnings: list[str] = []
    if request.ticket_ids:
        for tid_str in request.ticket_ids:
            try:
                tid = __import__("uuid").UUID(tid_str)
            except ValueError:
                continue
            ticket_result = await session.execute(
                select(Ticket)
                .where(Ticket.id == tid, Ticket.org_id == org_id)
            )
            ticket = ticket_result.scalar_one_or_none()
            if ticket and ticket.vendor_id:
                vendor_result = await session.execute(
                    select(Vendor).where(Vendor.id == ticket.vendor_id)
                )
                vendor = vendor_result.scalar_one_or_none()
                if vendor and vendor.vendor_status == "blocked":
                    blocked_cats = vendor.blocked_categories or []
                    if not blocked_cats or ticket.category in blocked_cats:
                        vendor_warnings.append(
                            f"Vendor '{vendor.name}' is blocked for {ticket.category} (ticket {tid_str[:8]})"
                        )

    task = DispatchTask(
        building_id=request.building_id,
        assigned_to=request.assigned_to,
        title=request.title,
        message=request.message,
        priority=priority,
        ticket_ids=request.ticket_ids,
        org_id=org_id,
    )
    session.add(task)
    await session.flush()

    # Attach relationships for response
    task.building = building
    task.assigned_user = assignee

    # Send push notification to assignee (fire-and-forget)
    if assignee and assignee.expo_push_token:
        urgent = priority == TaskPriority.URGENT
        await send_push_notification(
            to=assignee.expo_push_token,
            title=f"{'Urgent: ' if urgent else ''}{request.title}",
            body=request.message[:200],
            data={
                "type": "task_dispatch",
                "task_id": str(task.id),
                "building_id": str(task.building_id),
            },
        )

    # Broadcast via WebSocket to assigned user (if connected)
    if task.assigned_to:
        from src.services.ws_manager import ws_manager

        await ws_manager.send_to_user(
            task.assigned_to,
            {
                "type": "task_dispatched",
                "payload": {
                    "task_id": str(task.id),
                    "building_id": str(task.building_id),
                    "title": task.title,
                    "priority": task.priority.value,
                },
            },
        )

    return _task_to_response(task, vendor_warnings=vendor_warnings or None)


@router.get("/tasks", response_model=DispatchTaskListResponse)
async def list_dispatch_tasks(
    scope: ScopedOrg,
    building_id: UUID | None = None,
    assigned_to: UUID | None = None,
    status: list[str] | None = Query(None),
    session: AsyncSession = Depends(get_async_session),
):
    """List dispatch tasks with optional filters."""
    stmt = (
        select(DispatchTask)
        .where(*scope.filter_for(DispatchTask))
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.assigned_user),
        )
        .order_by(DispatchTask.created_at.desc())
    )

    if building_id is not None:
        stmt = stmt.where(DispatchTask.building_id == building_id)
    if assigned_to is not None:
        stmt = stmt.where(DispatchTask.assigned_to == assigned_to)
    if status:
        # Convert string status values to enum
        status_enums = []
        for s in status:
            try:
                status_enums.append(TaskStatus(s))
            except ValueError:
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid status: {s}",
                )
        stmt = stmt.where(DispatchTask.status.in_(status_enums))

    result = await session.execute(stmt)
    tasks = result.scalars().all()

    return DispatchTaskListResponse(
        tasks=[_task_to_response(t) for t in tasks]
    )


@router.get("/tasks/{task_id}", response_model=DispatchTaskResponse)
async def get_dispatch_task(
    task_id: UUID,
    scope: ScopedOrg,
    session: AsyncSession = Depends(get_async_session),
):
    """Get a single dispatch task."""
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, *scope.filter_for(DispatchTask))
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.assigned_user),
        )
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return _task_to_response(task)


@router.patch("/tasks/{task_id}/acknowledge", response_model=DispatchTaskResponse)
async def acknowledge_task(
    task_id: UUID,
    current_user: CaretakerUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Inspector acknowledges a dispatched task."""
    require_tenant_user(current_user)
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.assigned_user),
        )
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != TaskStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot acknowledge task with status '{task.status.value}'. Must be 'pending'.",
        )

    task.status = TaskStatus.ACKNOWLEDGED
    task.acknowledged_at = datetime.utcnow()
    await session.flush()

    # Broadcast via WebSocket
    if task.assigned_to:
        from src.services.ws_manager import ws_manager

        await ws_manager.send_to_user(
            task.assigned_to,
            {
                "type": "task_updated",
                "payload": {"task_id": str(task.id), "status": task.status.value},
            },
        )

    return _task_to_response(task)


@router.patch("/tasks/{task_id}/status", response_model=DispatchTaskResponse)
async def update_task_status(
    task_id: UUID,
    request: DispatchTaskStatusUpdate,
    current_user: PMUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Update task status (in_progress, completed, cancelled)."""
    require_tenant_user(current_user)
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.assigned_user),
        )
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    try:
        new_status = TaskStatus(request.status)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status: {request.status}",
        )

    task.status = new_status
    if new_status == TaskStatus.COMPLETED:
        task.completed_at = datetime.utcnow()

    await session.flush()

    # Broadcast via WebSocket
    if task.assigned_to:
        from src.services.ws_manager import ws_manager

        await ws_manager.send_to_user(
            task.assigned_to,
            {
                "type": "task_updated",
                "payload": {"task_id": str(task.id), "status": task.status.value},
            },
        )

    return _task_to_response(task)
