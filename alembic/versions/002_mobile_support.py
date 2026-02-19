"""Mobile support schema additions

Revision ID: 002
Revises: 001
Create Date: 2024-02-13

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add floor_count and units_per_floor to buildings
    op.add_column(
        "buildings",
        sa.Column("floor_count", sa.Integer(), nullable=True, server_default="5"),
    )
    op.add_column(
        "buildings",
        sa.Column("units_per_floor", sa.Integer(), nullable=True, server_default="4"),
    )

    # Add human_flagged to tickets
    op.add_column(
        "tickets",
        sa.Column("human_flagged", sa.Boolean(), nullable=True, server_default="false"),
    )
    op.create_index("ix_tickets_human_flagged", "tickets", ["human_flagged"], unique=False)

    # Add inspector_id and notes to inspections
    op.add_column(
        "inspections",
        sa.Column("inspector_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "inspections",
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_inspections_inspector_id", "inspections", ["inspector_id"], unique=False)


def downgrade() -> None:
    # Remove inspector_id and notes from inspections
    op.drop_index("ix_inspections_inspector_id", table_name="inspections")
    op.drop_column("inspections", "notes")
    op.drop_column("inspections", "inspector_id")

    # Remove human_flagged from tickets
    op.drop_index("ix_tickets_human_flagged", table_name="tickets")
    op.drop_column("tickets", "human_flagged")

    # Remove floor_count and units_per_floor from buildings
    op.drop_column("buildings", "units_per_floor")
    op.drop_column("buildings", "floor_count")
