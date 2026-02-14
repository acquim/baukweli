"""Hybrid auth: tenant_status on organizations, last_used_at on scim_tokens

Revision ID: 007
Revises: 006
Create Date: 2024-02-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add tenant_status to organizations (plain VARCHAR, not PG enum)
    op.add_column(
        "organizations",
        sa.Column(
            "tenant_status",
            sa.String(20),
            nullable=False,
            server_default="active",
        ),
    )

    # Add last_used_at to scim_tokens
    op.add_column(
        "scim_tokens",
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scim_tokens", "last_used_at")
    op.drop_column("organizations", "tenant_status")
