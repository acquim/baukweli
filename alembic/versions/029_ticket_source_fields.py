"""Add source_id and source_system columns to tickets table.

Revision ID: 029_ticket_source_fields
Revises: 028_unit_master_area
Create Date: 2026-02-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "029_ticket_source_fields"
down_revision = "028_unit_master_area"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("source_id", sa.String(128), nullable=True))
    op.add_column("tickets", sa.Column("source_system", sa.String(64), nullable=True))
    op.create_index("ix_tickets_source_id", "tickets", ["source_id"])
    op.create_index("ix_tickets_source_system", "tickets", ["source_system"])


def downgrade() -> None:
    op.drop_index("ix_tickets_source_system", table_name="tickets")
    op.drop_index("ix_tickets_source_id", table_name="tickets")
    op.drop_column("tickets", "source_system")
    op.drop_column("tickets", "source_id")
