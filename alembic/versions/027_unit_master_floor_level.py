"""Add floor_level, position, and portfolio_id columns to unit_master table.

Revision ID: 027_unit_master_floor_level
Revises: 026_building_erp_aliases
Create Date: 2026-02-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "027_unit_master_floor_level"
down_revision = "026_building_erp_aliases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("unit_master", sa.Column("floor_level", sa.String(64), nullable=True))
    op.add_column("unit_master", sa.Column("position", sa.String(64), nullable=True))
    op.add_column("unit_master", sa.Column("portfolio_id", sa.String(128), nullable=True))


def downgrade() -> None:
    op.drop_column("unit_master", "portfolio_id")
    op.drop_column("unit_master", "position")
    op.drop_column("unit_master", "floor_level")
