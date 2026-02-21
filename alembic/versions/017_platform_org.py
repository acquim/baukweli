"""Add is_platform flag to organizations table.

Revision ID: 017
Revises: 016
"""

from alembic import op
import sqlalchemy as sa

revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("is_platform", sa.Boolean, server_default="false", nullable=False),
    )
    # Mark the Baukweli org (created in 005) as the platform super-admin org
    op.execute("UPDATE organizations SET is_platform = true WHERE slug = 'baukweli'")


def downgrade() -> None:
    op.drop_column("organizations", "is_platform")
