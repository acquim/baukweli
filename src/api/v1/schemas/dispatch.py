"""Pydantic schemas for dispatch tasks and inspectors."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


# --- Inspector schemas ---


class InspectorCreate(BaseModel):
    name: str
    phone: str | None = None
    email: str | None = None


class InspectorResponse(BaseModel):
    id: UUID
    name: str
    phone: str | None = None
    email: str | None = None
    is_assigned: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BuildingAssignmentUpdate(BaseModel):
    user_ids: list[UUID]


class InspectorListResponse(BaseModel):
    inspectors: list[InspectorResponse]


# --- Caretaker schemas (users with caretaker role) ---


class CaretakerInfo(BaseModel):
    id: UUID
    name: str
    email: str

    model_config = {"from_attributes": True}


class CaretakerListResponse(BaseModel):
    caretakers: list[CaretakerInfo]


# --- DispatchTask schemas ---


class DispatchTaskCreate(BaseModel):
    building_id: UUID
    assigned_to: UUID | None = None
    title: str
    message: str
    priority: str = "urgent"
    ticket_ids: list[str] | None = None
    task_type: str = "manual"
    source_ticket_id: UUID | None = None


class DispatchTaskStatusUpdate(BaseModel):
    status: str


class DispatchTaskResponse(BaseModel):
    id: UUID
    building_id: UUID
    building_address: str
    assigned_to: UUID | None = None
    inspector_name: str | None = None
    title: str
    message: str
    priority: str
    status: str
    ticket_ids: list[str] | None = None
    vendor_warnings: list[str] | None = None
    task_type: str = "manual"
    source_ticket_id: UUID | None = None
    acknowledged_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DispatchTaskListResponse(BaseModel):
    tasks: list[DispatchTaskResponse]
