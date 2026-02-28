"""Add building_erp_aliases table and fix per-org unique constraint on buildings.

Revision ID: 026_building_erp_aliases
Revises: 025_unit_master
Create Date: 2026-02-26
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


# revision identifiers
revision = "026_building_erp_aliases"
down_revision = "025_unit_master"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Create building_erp_aliases table
    op.create_table(
        "building_erp_aliases",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "building_id",
            UUID(as_uuid=True),
            sa.ForeignKey("buildings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("erp_id", sa.String(128), nullable=False),
        sa.Column("erp_system", sa.String(64), nullable=True),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime,
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_alias_org_building",
        "building_erp_aliases",
        ["org_id", "building_id"],
    )
    op.create_unique_constraint(
        "uq_alias_org_erp",
        "building_erp_aliases",
        ["org_id", "erp_id"],
    )

    # 2. Seed aliases from existing buildings (one alias per building, erp_system=NULL)
    op.execute(
        """
        INSERT INTO building_erp_aliases (id, building_id, erp_id, org_id, created_at)
        SELECT gen_random_uuid(), id, erp_id, org_id, NOW()
        FROM buildings
        """
    )

    # 3. Drop global unique constraint on buildings.erp_id
    op.drop_constraint("buildings_erp_id_key", "buildings", type_="unique")

    # 4. Add per-org unique constraint
    op.create_unique_constraint(
        "uq_building_org_erp",
        "buildings",
        ["org_id", "erp_id"],
    )


def downgrade() -> None:
    # Remove per-org unique constraint
    op.drop_constraint("uq_building_org_erp", "buildings", type_="unique")

    # Restore global unique constraint
    op.create_unique_constraint("buildings_erp_id_key", "buildings", ["erp_id"])

    # Drop aliases table
    op.drop_constraint("uq_alias_org_erp", "building_erp_aliases", type_="unique")
    op.drop_index("ix_alias_org_building", table_name="building_erp_aliases")
    op.drop_table("building_erp_aliases")
