"""Organization ORM model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class TenantStatus(str, enum.Enum):
    """Tenant lifecycle status."""

    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class Organization(Base):
    """Organization entity representing a property management company."""

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    auth0_org_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    domain: Mapped[str | None] = mapped_column(String(256), nullable=True)
    settings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    tenant_status: Mapped[str] = mapped_column(
        String(20), default="active", server_default="active"
    )
    is_platform: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    users: Mapped[list["User"]] = relationship(  # noqa: F821
        "User",
        back_populates="organization",
        lazy="selectin",
    )
    role_mappings: Mapped[list["RoleMapping"]] = relationship(  # noqa: F821
        "RoleMapping",
        back_populates="organization",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Organization(id={self.id}, slug={self.slug})>"
