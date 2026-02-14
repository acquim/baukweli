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
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InspectorListResponse(BaseModel):
    inspectors: list[InspectorResponse]


# --- DispatchTask schemas ---


class DispatchTaskCreate(BaseModel):
    building_id: UUID
    assigned_to: UUID | None = None
    title: str
    message: str
    priority: str = "urgent"
    ticket_ids: list[str] | None = None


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
    acknowledged_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DispatchTaskListResponse(BaseModel):
    tasks: list[DispatchTaskResponse]
