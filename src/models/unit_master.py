"""Unit master data ORM model."""

import uuid
from datetime import datetime

from sqlalchemy import Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class UnitMaster(Base):
    """Master data record linking ERP building/unit IDs to real addresses and tenant info."""

    __tablename__ = "unit_master"
    __table_args__ = (
        Index(
            "ix_unit_master_org_building_unit",
            "org_id",
            "building_erp_id",
            "unit_id",
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    building_erp_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    unit_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    street_address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    city: Mapped[str | None] = mapped_column(String(256), nullable=True)
    zip_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tenant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tenant_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    tenant_email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    tenant_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    floor_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    position: Mapped[str | None] = mapped_column(String(64), nullable=True)
    floor_normalized: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position_normalized: Mapped[int | None] = mapped_column(Integer, nullable=True)
    portfolio_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    unit_area_sqm: Mapped[float | None] = mapped_column(Float, nullable=True)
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

    @property
    def full_address(self) -> str | None:
        """Build a full address string from components."""
        parts = []
        if self.street_address:
            parts.append(self.street_address)
        if self.zip_code and self.city:
            parts.append(f"{self.zip_code} {self.city}")
        elif self.city:
            parts.append(self.city)
        return ", ".join(parts) if parts else None

    def __repr__(self) -> str:
        return f"<UnitMaster(building={self.building_erp_id}, unit={self.unit_id})>"
