"""Building ORM model."""

import uuid
from datetime import datetime

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class Building(Base):
    """Building entity representing a property in the system."""

    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("org_id", "erp_id", name="uq_building_org_erp"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    erp_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
    )
    address: Mapped[str] = mapped_column(String(512), nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    floor_count: Mapped[int] = mapped_column(Integer, default=5)
    units_per_floor: Mapped[int] = mapped_column(Integer, default=4)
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
    tickets: Mapped[list["Ticket"]] = relationship(  # noqa: F821
        "Ticket",
        back_populates="building",
        lazy="selectin",
    )
    building_assignments: Mapped[list["BuildingAssignment"]] = relationship(  # noqa: F821
        "BuildingAssignment",
        lazy="selectin",
    )
    erp_aliases: Mapped[list["BuildingErpAlias"]] = relationship(  # noqa: F821
        "BuildingErpAlias",
        back_populates="building",
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Building(id={self.id}, erp_id={self.erp_id})>"
