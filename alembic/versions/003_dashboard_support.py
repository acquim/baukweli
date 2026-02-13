"""Dashboard support: vendors table, building geo, ticket vendor FK

Revision ID: 003
Revises: 002
Create Date: 2024-02-13

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add latitude and longitude to buildings
    op.add_column(
        "buildings",
        sa.Column("latitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "buildings",
        sa.Column("longitude", sa.Float(), nullable=True),
    )

    # Create vendors table
    op.create_table(
        "vendors",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(256), unique=True, nullable=False),
        sa.Column("contact_email", sa.String(256), nullable=True),
        sa.Column("phone", sa.String(64), nullable=True),
        sa.Column("specializations", sa.ARRAY(sa.String()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    # Add vendor_id FK to tickets
    op.add_column(
        "tickets",
        sa.Column("vendor_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_tickets_vendor_id",
        "tickets",
        "vendors",
        ["vendor_id"],
        ["id"],
    )
    op.create_index("ix_tickets_vendor_id", "tickets", ["vendor_id"], unique=False)


def downgrade() -> None:
    # Remove vendor_id from tickets
    op.drop_index("ix_tickets_vendor_id", table_name="tickets")
    op.drop_constraint("fk_tickets_vendor_id", "tickets", type_="foreignkey")
    op.drop_column("tickets", "vendor_id")

    # Drop vendors table
    op.drop_table("vendors")

    # Remove lat/lng from buildings
    op.drop_column("buildings", "longitude")
    op.drop_column("buildings", "latitude")
