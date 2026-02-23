"""add photo_hashes to inspections

Revision ID: 022_evidence_hashing
Revises: 021_audit_log_org_id
Create Date: 2026-02-23 10:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "022_evidence_hashing"
down_revision = "021_audit_log_org_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "inspections",
        sa.Column("photo_hashes", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("inspections", "photo_hashes")
