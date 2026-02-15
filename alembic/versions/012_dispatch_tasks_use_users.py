"""Migrate dispatch_tasks.assigned_to FK from inspectors to users

Revision ID: 012
Revises: 011
Create Date: 2024-02-15

"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop old FK constraint and index
    op.drop_constraint(
        "dispatch_tasks_assigned_to_fkey", "dispatch_tasks", type_="foreignkey"
    )

    # Nullify existing assigned_to values (inspector IDs won't match user IDs)
    op.execute("UPDATE dispatch_tasks SET assigned_to = NULL")

    # Add new FK to users table
    op.create_foreign_key(
        "dispatch_tasks_assigned_to_fkey",
        "dispatch_tasks",
        "users",
        ["assigned_to"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "dispatch_tasks_assigned_to_fkey", "dispatch_tasks", type_="foreignkey"
    )
    op.execute("UPDATE dispatch_tasks SET assigned_to = NULL")
    op.create_foreign_key(
        "dispatch_tasks_assigned_to_fkey",
        "dispatch_tasks",
        "inspectors",
        ["assigned_to"],
        ["id"],
    )
