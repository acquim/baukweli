"""Add geotag columns to inspections table.

Revision ID: 016
Revises: 015
"""

from alembic import op
import sqlalchemy as sa

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inspections", sa.Column("latitude", sa.Float, nullable=True))
    op.add_column("inspections", sa.Column("longitude", sa.Float, nullable=True))
    op.add_column("inspections", sa.Column("geotag_accuracy", sa.Float, nullable=True))


def downgrade() -> None:
    op.drop_column("inspections", "geotag_accuracy")
    op.drop_column("inspections", "longitude")
    op.drop_column("inspections", "latitude")
