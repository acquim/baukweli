"""Add vendor governance columns to vendors table.

Revision ID: 018
Revises: 017
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "vendors",
        sa.Column("vendor_status", sa.String(32), server_default="active", nullable=False),
    )
    op.add_column(
        "vendors",
        sa.Column("blocked_categories", JSONB, nullable=True),
    )
    op.add_column(
        "vendors",
        sa.Column("status_reason", sa.String(512), nullable=True),
    )
    op.add_column(
        "vendors",
        sa.Column("status_changed_at", sa.DateTime, nullable=True),
    )
    op.add_column(
        "vendors",
        sa.Column(
            "status_changed_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("vendors", "status_changed_by")
    op.drop_column("vendors", "status_changed_at")
    op.drop_column("vendors", "status_reason")
    op.drop_column("vendors", "blocked_categories")
    op.drop_column("vendors", "vendor_status")
