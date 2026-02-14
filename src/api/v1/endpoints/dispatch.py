"""Dispatch API endpoints for task management and inspector CRUD."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.dispatch import (
    DispatchTaskCreate,
    DispatchTaskListResponse,
    DispatchTaskResponse,
    DispatchTaskStatusUpdate,
    InspectorCreate,
    InspectorListResponse,
    InspectorResponse,
)
from src.core.auth import CurrentUser, InspectorUser, ManagerUser
from src.core.database import get_async_session
from src.models.building import Building
from src.models.dispatch_task import DispatchTask, TaskPriority, TaskStatus
from src.models.inspector import Inspector

router = APIRouter(prefix="/dispatch", tags=["dispatch"])


# --- Inspector endpoints ---


@router.get("/inspectors", response_model=InspectorListResponse)
async def list_inspectors(
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """List all inspectors."""
    result = await session.execute(
        select(Inspector)
        .where(Inspector.org_id == current_user.org_id)
        .order_by(Inspector.name)
    )
    inspectors = result.scalars().all()
    return InspectorListResponse(
        inspectors=[InspectorResponse.model_validate(i) for i in inspectors]
    )


@router.post("/inspectors", response_model=InspectorResponse, status_code=201)
async def create_inspector(
    request: InspectorCreate,
    current_user: ManagerUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new inspector."""
    inspector = Inspector(
        name=request.name,
        phone=request.phone,
        email=request.email,
        org_id=current_user.org_id,
    )
    session.add(inspector)
    await session.flush()
    return InspectorResponse.model_validate(inspector)


# --- Dispatch Task endpoints ---


def _task_to_response(task: DispatchTask) -> DispatchTaskResponse:
    """Convert a DispatchTask ORM object to a response schema."""
    return DispatchTaskResponse(
        id=task.id,
        building_id=task.building_id,
        building_address=task.building.address if task.building else "Unknown",
        assigned_to=task.assigned_to,
        inspector_name=task.inspector.name if task.inspector else None,
        title=task.title,
        message=task.message,
        priority=task.priority.value,
        status=task.status.value,
        ticket_ids=task.ticket_ids,
        acknowledged_at=task.acknowledged_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.post("/tasks", response_model=DispatchTaskResponse, status_code=201)
async def create_dispatch_task(
    request: DispatchTaskCreate,
    current_user: ManagerUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Create a dispatch task (PM sends from Quick Task modal)."""
    org_id = current_user.org_id

    # Validate building exists and belongs to org
    result = await session.execute(
        select(Building).where(Building.id == request.building_id, Building.org_id == org_id)
    )
    building = result.scalar_one_or_none()
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Validate inspector exists (if assigned) and belongs to org
    inspector = None
    if request.assigned_to:
        result = await session.execute(
            select(Inspector).where(
                Inspector.id == request.assigned_to, Inspector.org_id == org_id
            )
        )
        inspector = result.scalar_one_or_none()
        if not inspector:
            raise HTTPException(status_code=404, detail="Inspector not found")

    # Validate priority
    try:
        priority = TaskPriority(request.priority)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid priority: {request.priority}. Must be 'urgent' or 'normal'.",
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
    task.inspector = inspector

    return _task_to_response(task)


@router.get("/tasks", response_model=DispatchTaskListResponse)
async def list_dispatch_tasks(
    current_user: CurrentUser,
    building_id: UUID | None = None,
    assigned_to: UUID | None = None,
    status: list[str] | None = Query(None),
    session: AsyncSession = Depends(get_async_session),
):
    """List dispatch tasks with optional filters."""
    stmt = (
        select(DispatchTask)
        .where(DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.inspector),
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
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Get a single dispatch task."""
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.inspector),
        )
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return _task_to_response(task)


@router.patch("/tasks/{task_id}/acknowledge", response_model=DispatchTaskResponse)
async def acknowledge_task(
    task_id: UUID,
    current_user: InspectorUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Inspector acknowledges a dispatched task."""
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.inspector),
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

    return _task_to_response(task)


@router.patch("/tasks/{task_id}/status", response_model=DispatchTaskResponse)
async def update_task_status(
    task_id: UUID,
    request: DispatchTaskStatusUpdate,
    current_user: ManagerUser,
    session: AsyncSession = Depends(get_async_session),
):
    """Update task status (in_progress, completed, cancelled)."""
    result = await session.execute(
        select(DispatchTask)
        .where(DispatchTask.id == task_id, DispatchTask.org_id == current_user.org_id)
        .options(
            selectinload(DispatchTask.building),
            selectinload(DispatchTask.inspector),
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

    return _task_to_response(task)
