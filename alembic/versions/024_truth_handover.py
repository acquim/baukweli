"""Add truth handover: WORK_DONE/VERIFIED statuses, inspection_type, dispatch task_type.

Revision ID: 024_truth_handover
Revises: 023_warranty_certificates
Create Date: 2026-02-24
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


# revision identifiers
revision = "024_truth_handover"
down_revision = "023_warranty_certificates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add new enum values for ticket status (must be outside transaction for PG)
    op.execute("ALTER TYPE ticketstatus ADD VALUE IF NOT EXISTS 'work_done'")
    op.execute("ALTER TYPE ticketstatus ADD VALUE IF NOT EXISTS 'verified'")

    # Inspection type column (baseline vs verification)
    op.add_column(
        "inspections",
        sa.Column(
            "inspection_type",
            sa.String(32),
            server_default="baseline",
            nullable=False,
        ),
    )

    # Dispatch task type + source ticket
    op.add_column(
        "dispatch_tasks",
        sa.Column(
            "task_type",
            sa.String(32),
            server_default="manual",
            nullable=False,
        ),
    )
    op.add_column(
        "dispatch_tasks",
        sa.Column(
            "source_ticket_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tickets.id"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_dispatch_tasks_source_ticket_id",
        "dispatch_tasks",
        ["source_ticket_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_dispatch_tasks_source_ticket_id", table_name="dispatch_tasks")
    op.drop_column("dispatch_tasks", "source_ticket_id")
    op.drop_column("dispatch_tasks", "task_type")
    op.drop_column("inspections", "inspection_type")
    # Note: PostgreSQL does not support removing enum values
