"""SCIM provisioning: external_id on users, scim_tokens table

Revision ID: 006
Revises: 005
Create Date: 2024-02-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add external_id to users table
    op.add_column("users", sa.Column("external_id", sa.String(256), nullable=True))
    op.create_index("ix_users_external_id", "users", ["external_id"])
    # Unique constraint per org (partial index: only where external_id is not null)
    op.execute(
        "CREATE UNIQUE INDEX uq_users_external_id_org "
        "ON users (external_id, org_id) "
        "WHERE external_id IS NOT NULL"
    )

    # Create scim_tokens table
    op.create_table(
        "scim_tokens",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("description", sa.String(256), nullable=True),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_scim_tokens_org_id", "scim_tokens", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_scim_tokens_org_id", table_name="scim_tokens")
    op.drop_table("scim_tokens")
    op.execute("DROP INDEX IF EXISTS uq_users_external_id_org")
    op.drop_index("ix_users_external_id", table_name="users")
    op.drop_column("users", "external_id")
