"""add org_id to audit_log

Revision ID: 021_audit_log_org_id
Revises: 020_notifications
Create Date: 2026-02-22 14:30:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "021_audit_log_org_id"
down_revision = "020_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "audit_log",
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=True, index=True),
    )
    # Backfill org_id from tickets.org_id
    op.execute(
        """
        UPDATE audit_log
        SET org_id = tickets.org_id
        FROM tickets
        WHERE audit_log.ticket_id = tickets.id
          AND audit_log.org_id IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("audit_log", "org_id")
