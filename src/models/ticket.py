"""Ticket ORM model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class TicketStatus(str, enum.Enum):
    """Ticket status enum."""

    DETECTED = "detected"
    ASSIGNED = "assigned"
    INSPECTED = "inspected"
    WORK_DONE = "work_done"
    VERIFIED = "verified"
    RESOLVED = "resolved"


class Ticket(Base):
    """Maintenance ticket entity."""

    __tablename__ = "tickets"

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
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    description_clean: Mapped[str] = mapped_column(Text, nullable=False)
    category_raw: Mapped[str | None] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    is_ghost: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    ghost_related_ids: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    unit_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, values_callable=lambda e: [x.value for x in e]),
        default=TicketStatus.DETECTED,
    )
    ticket_created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )
    content_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    source_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )
    source_system: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    human_flagged: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vendors.id"),
        nullable=True,
        index=True,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    # Relationships
    building: Mapped["Building"] = relationship(  # noqa: F821
        "Building",
        back_populates="tickets",
    )
    vendor: Mapped["Vendor | None"] = relationship(  # noqa: F821
        "Vendor",
        back_populates="tickets",
    )
    inspections: Mapped[list["Inspection"]] = relationship(  # noqa: F821
        "Inspection",
        back_populates="ticket",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_tickets_category", "category"),
        Index("ix_tickets_ticket_created_at", "ticket_created_at"),
    )

    def __repr__(self) -> str:
        return f"<Ticket(id={self.id}, category={self.category}, is_ghost={self.is_ghost})>"
