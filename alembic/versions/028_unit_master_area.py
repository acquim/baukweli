"""Add unit_area_sqm column to unit_master table.

Revision ID: 028_unit_master_area
Revises: 027_unit_master_floor_level
Create Date: 2026-02-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "028_unit_master_area"
down_revision = "027_unit_master_floor_level"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("unit_master", sa.Column("unit_area_sqm", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("unit_master", "unit_area_sqm")
