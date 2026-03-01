"""Normalize floor/position data on tickets and unit_master.

Revision ID: 031_normalize_floor_position
Revises: 030_custom_col_mapping_type
Create Date: 2026-03-01
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "031_normalize_floor_position"
down_revision = "030_custom_col_mapping_type"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add columns
    op.add_column("tickets", sa.Column("floor", sa.Integer(), nullable=True))
    op.add_column("tickets", sa.Column("position", sa.Integer(), nullable=True))
    op.add_column("unit_master", sa.Column("floor_normalized", sa.Integer(), nullable=True))
    op.add_column("unit_master", sa.Column("position_normalized", sa.Integer(), nullable=True))

    # Backfill existing data
    bind = op.get_bind()

    # Import parser functions
    from src.utils.unit_parser import normalize_floor_level, normalize_position, parse_unit_position

    # 1) Backfill tickets with non-null unit_id
    rows = bind.execute(
        sa.text("SELECT id, unit_id FROM tickets WHERE unit_id IS NOT NULL")
    ).fetchall()
    for row in rows:
        ticket_id, unit_id = row
        floor, pos = parse_unit_position(unit_id, 99, 99)
        bind.execute(
            sa.text("UPDATE tickets SET floor = :floor, position = :pos WHERE id = :id"),
            {"floor": floor, "pos": pos, "id": ticket_id},
        )

    # 2) Backfill unit_master
    um_rows = bind.execute(
        sa.text("SELECT id, unit_id, floor_level, position FROM unit_master")
    ).fetchall()
    for row in um_rows:
        um_id, unit_id, floor_level, position_raw = row
        floor_n = normalize_floor_level(floor_level)
        pos_n = normalize_position(position_raw)
        # Fall back to unit_id parsing if either is None
        if floor_n is None or pos_n is None:
            fl, ps = parse_unit_position(unit_id, 99, 99)
            if floor_n is None:
                floor_n = fl
            if pos_n is None:
                pos_n = ps
        bind.execute(
            sa.text(
                "UPDATE unit_master SET floor_normalized = :floor_n, position_normalized = :pos_n WHERE id = :id"
            ),
            {"floor_n": floor_n, "pos_n": pos_n, "id": um_id},
        )

    # 3) Update building dimensions from actual ticket data
    bld_rows = bind.execute(
        sa.text(
            "SELECT b.id, b.erp_id, b.org_id, b.floor_count, b.units_per_floor "
            "FROM buildings b"
        )
    ).fetchall()
    for bld in bld_rows:
        bld_id, erp_id, org_id, current_fc, current_upf = bld
        current_fc = current_fc or 5
        current_upf = current_upf or 4

        # Max from tickets
        t_row = bind.execute(
            sa.text(
                "SELECT MAX(floor), MAX(position) FROM tickets WHERE building_id = :bid"
            ),
            {"bid": bld_id},
        ).fetchone()
        max_floor_t = (t_row[0] or 0) if t_row else 0
        max_pos_t = (t_row[1] or 0) if t_row else 0

        # Max from unit_master
        um_row = bind.execute(
            sa.text(
                "SELECT MAX(floor_normalized), MAX(position_normalized) "
                "FROM unit_master WHERE building_erp_id = :erp_id AND org_id = :org_id"
            ),
            {"erp_id": erp_id, "org_id": org_id},
        ).fetchone()
        max_floor_um = (um_row[0] or 0) if um_row else 0
        max_pos_um = (um_row[1] or 0) if um_row else 0

        actual_fc = max(max_floor_t, max_floor_um) + 1
        actual_upf = max(max_pos_t, max_pos_um)

        new_fc = max(current_fc, actual_fc)
        new_upf = max(current_upf, actual_upf)

        if new_fc != current_fc or new_upf != current_upf:
            bind.execute(
                sa.text(
                    "UPDATE buildings SET floor_count = :fc, units_per_floor = :upf WHERE id = :id"
                ),
                {"fc": new_fc, "upf": new_upf, "id": bld_id},
            )


def downgrade() -> None:
    op.drop_column("unit_master", "position_normalized")
    op.drop_column("unit_master", "floor_normalized")
    op.drop_column("tickets", "position")
    op.drop_column("tickets", "floor")
