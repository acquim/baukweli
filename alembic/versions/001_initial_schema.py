"""Initial schema

Revision ID: 001
Revises:
Create Date: 2024-01-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create ticket status enum
    ticket_status_enum = postgresql.ENUM(
        "detected",
        "assigned",
        "inspected",
        "resolved",
        name="ticketstatus",
        create_type=False,
    )
    ticket_status_enum.create(op.get_bind(), checkfirst=True)

    # Create buildings table
    op.create_table(
        "buildings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("erp_id", sa.String(length=128), nullable=False),
        sa.Column("address", sa.String(length=512), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=True, server_default="0.0"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("erp_id"),
    )
    op.create_index("ix_buildings_erp_id", "buildings", ["erp_id"], unique=False)

    # Create tickets table
    op.create_table(
        "tickets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("building_id", sa.UUID(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("description_clean", sa.Text(), nullable=False),
        sa.Column("category_raw", sa.String(length=128), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("is_ghost", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column("ghost_related_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("unit_id", sa.String(length=128), nullable=True),
        sa.Column(
            "status",
            ticket_status_enum,
            nullable=True,
            server_default="detected",
        ),
        sa.Column("ticket_created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["building_id"],
            ["buildings.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tickets_building_id", "tickets", ["building_id"], unique=False)
    op.create_index("ix_tickets_is_ghost", "tickets", ["is_ghost"], unique=False)
    op.create_index("ix_tickets_unit_id", "tickets", ["unit_id"], unique=False)
    op.create_index("ix_tickets_content_hash", "tickets", ["content_hash"], unique=False)
    op.create_index("ix_tickets_category", "tickets", ["category"], unique=False)
    op.create_index("ix_tickets_ticket_created_at", "tickets", ["ticket_created_at"], unique=False)

    # Create raw_tickets table
    op.create_table(
        "raw_tickets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("source_system", sa.String(length=64), nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("raw_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("ingested_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_raw_tickets_source_id", "raw_tickets", ["source_id"], unique=False)
    op.create_index("ix_raw_tickets_content_hash", "raw_tickets", ["content_hash"], unique=False)

    # Create inspections table
    op.create_table(
        "inspections",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("photo_urls", sa.ARRAY(sa.String()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inspections_ticket_id", "inspections", ["ticket_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_inspections_ticket_id", table_name="inspections")
    op.drop_table("inspections")

    op.drop_index("ix_raw_tickets_content_hash", table_name="raw_tickets")
    op.drop_index("ix_raw_tickets_source_id", table_name="raw_tickets")
    op.drop_table("raw_tickets")

    op.drop_index("ix_tickets_ticket_created_at", table_name="tickets")
    op.drop_index("ix_tickets_category", table_name="tickets")
    op.drop_index("ix_tickets_content_hash", table_name="tickets")
    op.drop_index("ix_tickets_unit_id", table_name="tickets")
    op.drop_index("ix_tickets_is_ghost", table_name="tickets")
    op.drop_index("ix_tickets_building_id", table_name="tickets")
    op.drop_table("tickets")

    op.drop_index("ix_buildings_erp_id", table_name="buildings")
    op.drop_table("buildings")

    # Drop enum type
    ticket_status_enum = postgresql.ENUM(
        "detected",
        "assigned",
        "inspected",
        "resolved",
        name="ticketstatus",
    )
    ticket_status_enum.drop(op.get_bind(), checkfirst=True)
