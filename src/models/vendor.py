"""Vendor ORM model."""

import uuid
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class Vendor(Base):
    """Vendor entity representing a service provider."""

    __tablename__ = "vendors"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    contact_email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    specializations: Mapped[list[str] | None] = mapped_column(
        ARRAY(String),
        nullable=True,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    # Governance fields
    vendor_status: Mapped[str] = mapped_column(
        String(32), server_default="active", nullable=False, default="active"
    )
    blocked_categories: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    status_reason: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status_changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    tickets: Mapped[list["Ticket"]] = relationship(  # noqa: F821
        "Ticket",
        back_populates="vendor",
        lazy="selectin",
    )
    status_changed_by_user: Mapped["User | None"] = relationship(  # noqa: F821
        "User",
        foreign_keys=[status_changed_by],
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Vendor(id={self.id}, name={self.name})>"
