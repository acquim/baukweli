"""Expand UserRole enum: add pm, caretaker, auditor; migrate manager→pm, inspector→caretaker

Revision ID: 008
Revises: 007
Create Date: 2026-02-14

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # PG cannot ADD VALUE to enum inside a transaction — use autocommit_block
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'pm'")
        op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'caretaker'")
        op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'auditor'")

    # Migrate existing data to new role names
    op.execute("UPDATE users SET role = 'pm' WHERE role = 'manager'")
    op.execute("UPDATE users SET role = 'caretaker' WHERE role = 'inspector'")


def downgrade() -> None:
    # Reverse data migration (old enum values remain — PG can't drop enum values)
    op.execute("UPDATE users SET role = 'manager' WHERE role = 'pm'")
    op.execute("UPDATE users SET role = 'inspector' WHERE role = 'caretaker'")
    # Note: 'auditor' users would need manual handling on downgrade
