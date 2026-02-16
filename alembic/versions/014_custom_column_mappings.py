"""Add custom_column_mappings table for fuzzy-matched schemas

Revision ID: 014
Revises: 013
Create Date: 2024-02-16

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "custom_column_mappings",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("erp_system_hint", sa.String(128), nullable=True),
        sa.Column("source_column", sa.String(256), nullable=False),
        sa.Column("canonical_field", sa.String(64), nullable=False),
        sa.Column("confidence", sa.Integer(), nullable=False, server_default="100"),
        sa.Column(
            "confirmed_by",
            sa.dialects.postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_custom_col_map_org_erp",
        "custom_column_mappings",
        ["org_id", "erp_system_hint"],
    )


def downgrade() -> None:
    op.drop_index("ix_custom_col_map_org_erp", table_name="custom_column_mappings")
    op.drop_table("custom_column_mappings")
