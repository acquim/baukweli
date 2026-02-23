"""DispatchTask ORM model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class TaskStatus(str, enum.Enum):
    """Dispatch task status."""

    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskPriority(str, enum.Enum):
    """Dispatch task priority."""

    URGENT = "urgent"
    NORMAL = "normal"


class DispatchTask(Base):
    """Dispatch task for sending quick tasks to inspectors."""

    __tablename__ = "dispatch_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    building_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("buildings.id"),
        nullable=False,
        index=True,
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[TaskPriority] = mapped_column(
        Enum(TaskPriority, values_callable=lambda e: [x.value for x in e]),
        default=TaskPriority.URGENT,
    )
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, values_callable=lambda e: [x.value for x in e]),
        default=TaskStatus.PENDING,
    )
    ticket_ids: Mapped[list[str] | None] = mapped_column(
        ARRAY(String),
        nullable=True,
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    task_type: Mapped[str] = mapped_column(
        String(32), default="manual", server_default="manual", nullable=False
    )
    source_ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tickets.id"), nullable=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    building: Mapped["Building"] = relationship(  # noqa: F821
        "Building",
    )
    assigned_user: Mapped["User | None"] = relationship(  # noqa: F821
        "User",
        foreign_keys=[assigned_to],
    )
    source_ticket: Mapped["Ticket | None"] = relationship(  # noqa: F821
        "Ticket",
        foreign_keys=[source_ticket_id],
    )

    __table_args__ = (
        Index("ix_dispatch_tasks_source_ticket_id", "source_ticket_id"),
    )

    def __repr__(self) -> str:
        return f"<DispatchTask(id={self.id}, status={self.status})>"
