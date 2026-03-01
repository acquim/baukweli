"""Add mapping_type column to custom_column_mappings table.

Revision ID: 030_custom_col_mapping_type
Revises: 029_ticket_source_fields
Create Date: 2026-02-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "030_custom_col_mapping_type"
down_revision = "029_ticket_source_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "custom_column_mappings",
        sa.Column("mapping_type", sa.String(32), nullable=False, server_default="ticket"),
    )


def downgrade() -> None:
    op.drop_column("custom_column_mappings", "mapping_type")
