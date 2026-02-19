"""Add building_assignments join table for building-inspector many-to-many

Revision ID: 010
Revises: 009
Create Date: 2026-02-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "building_assignments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "building_id",
            UUID(as_uuid=True),
            sa.ForeignKey("buildings.id"),
            nullable=False,
        ),
        sa.Column(
            "inspector_id",
            UUID(as_uuid=True),
            sa.ForeignKey("inspectors.id"),
            nullable=False,
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("building_id", "inspector_id", name="uq_building_inspector"),
    )
    op.create_index("ix_building_assignments_building_id", "building_assignments", ["building_id"])
    op.create_index("ix_building_assignments_inspector_id", "building_assignments", ["inspector_id"])
    op.create_index("ix_building_assignments_org_id", "building_assignments", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_building_assignments_org_id")
    op.drop_index("ix_building_assignments_inspector_id")
    op.drop_index("ix_building_assignments_building_id")
    op.drop_table("building_assignments")
