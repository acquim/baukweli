"""Add expo_push_token column to users table

Revision ID: 013
Revises: 012
Create Date: 2024-02-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("expo_push_token", sa.String(256), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "expo_push_token")
