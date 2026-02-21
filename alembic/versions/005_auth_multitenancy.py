"""Auth & multi-tenancy: organizations, users, org_id on all core tables

Revision ID: 005
Revises: 004
Create Date: 2024-02-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Default org ID used for backfilling existing rows
DEFAULT_ORG_ID = "00000000-0000-4000-a000-000000000001"


def upgrade() -> None:
    # 1. Create userrole enum
    op.execute(
        "CREATE TYPE userrole AS ENUM ('admin', 'manager', 'inspector', 'viewer')"
    )

    # 2. Create organizations table
    op.execute(f"""
        CREATE TABLE organizations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(256) NOT NULL,
            slug VARCHAR(128) NOT NULL UNIQUE,
            auth0_org_id VARCHAR(128) UNIQUE,
            domain VARCHAR(256),
            settings JSONB,
            created_at TIMESTAMP DEFAULT now(),
            updated_at TIMESTAMP DEFAULT now()
        )
    """)
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    # 3. Create users table
    op.execute("""
        CREATE TABLE users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            auth0_sub VARCHAR(256) NOT NULL UNIQUE,
            email VARCHAR(256) NOT NULL,
            name VARCHAR(256),
            role userrole DEFAULT 'viewer',
            org_id UUID NOT NULL REFERENCES organizations(id),
            is_active BOOLEAN DEFAULT true,
            last_login_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT now(),
            updated_at TIMESTAMP DEFAULT now()
        )
    """)
    op.create_index("ix_users_auth0_sub", "users", ["auth0_sub"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_org_id", "users", ["org_id"])

    # 4. Insert default organization
    op.execute(f"""
        INSERT INTO organizations (id, name, slug, domain)
        VALUES ('{DEFAULT_ORG_ID}', 'Baukweli', 'baukweli', 'baukweli.com')
    """)

    # 5. Add org_id columns (nullable first) to all core tables
    tables = [
        "buildings",
        "tickets",
        "vendors",
        "inspections",
        "inspectors",
        "dispatch_tasks",
        "raw_tickets",
    ]
    for table in tables:
        op.add_column(
            table,
            sa.Column("org_id", UUID(as_uuid=True), nullable=True),
        )

    # 6. Backfill existing rows with default org
    for table in tables:
        op.execute(
            f"UPDATE {table} SET org_id = '{DEFAULT_ORG_ID}' WHERE org_id IS NULL"
        )

    # 7. Set NOT NULL and add FK + index
    for table in tables:
        op.alter_column(table, "org_id", nullable=False)
        op.create_foreign_key(
            f"fk_{table}_org_id",
            table,
            "organizations",
            ["org_id"],
            ["id"],
        )
        op.create_index(f"ix_{table}_org_id", table, ["org_id"])

    # 8. Composite indexes for common queries
    op.create_index(
        "ix_tickets_org_building", "tickets", ["org_id", "building_id"]
    )
    op.create_index(
        "ix_tickets_org_category", "tickets", ["org_id", "category"]
    )


def downgrade() -> None:
    # Drop composite indexes
    op.drop_index("ix_tickets_org_category", table_name="tickets")
    op.drop_index("ix_tickets_org_building", table_name="tickets")

    # Drop org_id from all tables
    tables = [
        "buildings",
        "tickets",
        "vendors",
        "inspections",
        "inspectors",
        "dispatch_tasks",
        "raw_tickets",
    ]
    for table in tables:
        op.drop_index(f"ix_{table}_org_id", table_name=table)
        op.drop_constraint(f"fk_{table}_org_id", table, type_="foreignkey")
        op.drop_column(table, "org_id")

    # Drop tables
    op.drop_index("ix_users_org_id", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_auth0_sub", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_table("organizations")

    # Drop enum
    sa.Enum(name="userrole").drop(op.get_bind(), checkfirst=True)
