"""BuildingErpAlias ORM model for cross-ERP building identity."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class BuildingErpAlias(Base):
    """Maps an ERP-specific building ID to a canonical building record.

    Enables the same physical building imported from multiple ERP sources
    (e.g. Domus "102", Aareon "DE-102") to resolve to one canonical Building.
    """

    __tablename__ = "building_erp_aliases"
    __table_args__ = (
        UniqueConstraint("org_id", "erp_id", name="uq_alias_org_erp"),
        Index("ix_alias_org_building", "org_id", "building_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    building_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=False,
    )
    erp_id: Mapped[str] = mapped_column(String(128), nullable=False)
    erp_system: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    building: Mapped["Building"] = relationship(  # noqa: F821
        "Building",
        back_populates="erp_aliases",
    )

    def __repr__(self) -> str:
        return f"<BuildingErpAlias(erp_id={self.erp_id}, building_id={self.building_id})>"
