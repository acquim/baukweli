"""Warranty Certificate ORM model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class CertificateStatus(str, enum.Enum):
    """Warranty certificate status."""

    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class WarrantyCertificate(Base):
    """Compliance warranty certificate for a building."""

    __tablename__ = "warranty_certificates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("buildings.id"),
        nullable=False,
        index=True,
    )
    certificate_number: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=CertificateStatus.ACTIVE.value
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    evidence_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    evidence_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    building: Mapped["Building"] = relationship("Building", lazy="selectin")  # noqa: F821
    organization: Mapped["Organization"] = relationship("Organization", lazy="selectin")  # noqa: F821

    def __repr__(self) -> str:
        return f"<WarrantyCertificate(id={self.id}, building_id={self.building_id}, status={self.status})>"
