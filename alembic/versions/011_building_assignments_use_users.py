"""Change building_assignments FK from inspector_id to user_id

Revision ID: 011
Revises: 010
Create Date: 2026-02-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop old inspector_id column and constraints
    op.drop_constraint("uq_building_inspector", "building_assignments", type_="unique")
    op.drop_index("ix_building_assignments_inspector_id")
    op.drop_column("building_assignments", "inspector_id")

    # Add user_id column referencing users table
    op.add_column(
        "building_assignments",
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
    )
    op.create_index("ix_building_assignments_user_id", "building_assignments", ["user_id"])
    op.create_unique_constraint("uq_building_user", "building_assignments", ["building_id", "user_id"])


def downgrade() -> None:
    op.drop_constraint("uq_building_user", "building_assignments", type_="unique")
    op.drop_index("ix_building_assignments_user_id")
    op.drop_column("building_assignments", "user_id")

    op.add_column(
        "building_assignments",
        sa.Column("inspector_id", UUID(as_uuid=True), sa.ForeignKey("inspectors.id"), nullable=False),
    )
    op.create_index("ix_building_assignments_inspector_id", "building_assignments", ["inspector_id"])
    op.create_unique_constraint("uq_building_inspector", "building_assignments", ["building_id", "inspector_id"])
