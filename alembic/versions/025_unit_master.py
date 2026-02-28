"""Add unit_master table for ERP master data (Stammdaten).

Revision ID: 025_unit_master
Revises: 024_truth_handover
Create Date: 2026-02-25
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


# revision identifiers
revision = "025_unit_master"
down_revision = "024_truth_handover"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "unit_master",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("building_erp_id", sa.String(128), nullable=False, index=True),
        sa.Column("unit_id", sa.String(128), nullable=False, index=True),
        sa.Column("street_address", sa.String(512), nullable=True),
        sa.Column("city", sa.String(256), nullable=True),
        sa.Column("zip_code", sa.String(20), nullable=True),
        sa.Column("tenant_id", sa.String(128), nullable=True),
        sa.Column("tenant_name", sa.String(256), nullable=True),
        sa.Column("tenant_email", sa.String(256), nullable=True),
        sa.Column("tenant_phone", sa.String(64), nullable=True),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_unit_master_org_building_unit",
        "unit_master",
        ["org_id", "building_erp_id", "unit_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_unit_master_org_building_unit", table_name="unit_master")
    op.drop_table("unit_master")
