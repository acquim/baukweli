"""Custom column mapping ORM model for fuzzy-matched schemas."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class CustomColumnMapping(Base):
    """Stores user-confirmed column mappings for unknown ERP schemas."""

    __tablename__ = "custom_column_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
    )
    erp_system_hint: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    source_column: Mapped[str] = mapped_column(String(256), nullable=False)
    canonical_field: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    mapping_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ticket", server_default="ticket"
    )
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    __table_args__ = (
        Index("ix_custom_col_map_org_erp", "org_id", "erp_system_hint"),
    )

    def __repr__(self) -> str:
        return (
            f"<CustomColumnMapping(source={self.source_column!r}, "
            f"canonical={self.canonical_field!r}, confidence={self.confidence})>"
        )
