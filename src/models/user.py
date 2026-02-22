"""User ORM model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class UserRole(str, enum.Enum):
    """User role enum."""

    ADMIN = "admin"
    PM = "pm"
    CARETAKER = "caretaker"
    AUDITOR = "auditor"
    VIEWER = "viewer"
    # Deprecated — kept for PG backward compat (can't drop enum values)
    MANAGER = "manager"
    INSPECTOR = "inspector"


class User(Base):
    """User entity linked to Auth0 identity."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("external_id", "org_id", name="uq_users_external_id_org"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    auth0_sub: Mapped[str] = mapped_column(
        String(256), unique=True, index=True, nullable=False
    )
    external_id: Mapped[str | None] = mapped_column(
        String(256), nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(256), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, values_callable=lambda e: [x.value for x in e]),
        default=UserRole.VIEWER,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(nullable=True)
    expo_push_token: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(  # noqa: F821
        "Organization",
        back_populates="users",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, role={self.role})>"
