"""Dispatch tasks: inspectors table, dispatch_tasks table

Revision ID: 004
Revises: 003
Create Date: 2024-02-13

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enums and tables via raw SQL to avoid SQLAlchemy enum auto-creation issues
    op.execute("CREATE TYPE taskstatus AS ENUM ('pending', 'acknowledged', 'in_progress', 'completed', 'cancelled')")
    op.execute("CREATE TYPE taskpriority AS ENUM ('urgent', 'normal')")

    op.execute("""
        CREATE TABLE inspectors (
            id UUID PRIMARY KEY,
            name VARCHAR(256) NOT NULL,
            phone VARCHAR(64),
            email VARCHAR(256),
            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
    """)

    op.execute("""
        CREATE TABLE dispatch_tasks (
            id UUID PRIMARY KEY,
            building_id UUID NOT NULL REFERENCES buildings(id),
            assigned_to UUID REFERENCES inspectors(id),
            title VARCHAR(512) NOT NULL,
            message TEXT NOT NULL,
            priority taskpriority DEFAULT 'urgent',
            status taskstatus DEFAULT 'pending',
            ticket_ids TEXT[],
            acknowledged_at TIMESTAMP,
            completed_at TIMESTAMP,
            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
    """)

    op.create_index(
        "ix_dispatch_tasks_building_id", "dispatch_tasks", ["building_id"]
    )
    op.create_index(
        "ix_dispatch_tasks_assigned_to", "dispatch_tasks", ["assigned_to"]
    )


def downgrade() -> None:
    op.drop_index("ix_dispatch_tasks_assigned_to", table_name="dispatch_tasks")
    op.drop_index("ix_dispatch_tasks_building_id", table_name="dispatch_tasks")
    op.drop_table("dispatch_tasks")
    op.drop_table("inspectors")

    # Drop enums
    sa.Enum(name="taskstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="taskpriority").drop(op.get_bind(), checkfirst=True)
