"""Unit ID parsing utility for extracting floor and position from unit identifiers."""

import logging
import re

_log = logging.getLogger(__name__)

# Reasonable limits for German residential/commercial buildings
_MAX_FLOOR = 15
_MAX_POS = 15


def normalize_floor_level(raw: str | None) -> int | None:
    """Normalize a German floor level string to an integer.

    Mappings:
    - "EG" / "Erdgeschoss" / "HP" / "Hochparterre" → 0
    - "1. OG" / "1.OG" / "1 OG" → 1
    - "OG" alone → 1
    - "UG" / "Untergeschoss" / "Keller" / "Souterrain" → -1
    - "1. UG" / "2. UG" → -1, -2
    - "DG" / "Dachgeschoss" → None (ambiguous without building context)
    - Plain digits "0", "3" → int(value)
    - None / empty → None
    """
    if raw is None:
        return None
    s = raw.strip().upper()
    if not s:
        return None

    # Plain digits
    if s.lstrip("-").isdigit():
        return int(s)

    # Ground floor
    if s in ("EG", "ERDGESCHOSS", "HP", "HOCHPARTERRE"):
        return 0

    # Dachgeschoss — ambiguous
    if s in ("DG", "DACHGESCHOSS"):
        return None

    # Upper floors: "3. OG", "3.OG", "3 OG", "OG"
    og_match = re.match(r"^(\d+)\s*\.?\s*OG$", s)
    if og_match:
        return int(og_match.group(1))
    if s == "OG":
        return 1

    # Basement: "2. UG", "UG", "Untergeschoss", "Keller", "Souterrain"
    ug_match = re.match(r"^(\d+)\s*\.?\s*UG$", s)
    if ug_match:
        return -int(ug_match.group(1))
    if s in ("UG", "UNTERGESCHOSS", "KELLER", "SOUTERRAIN"):
        return -1

    return None


def normalize_position(raw: str | None) -> int | None:
    """Normalize a position string to an integer.

    - Digits with leading zeros: "01", "3" → int(value)
    - Letters: "A" → 1, "B" → 2, "C" → 3
    - German position words: "Links" → 1, "Mitte" → 2, "Rechts" → 3
    - Full-floor indicators: "Voll" / "Vollgeschoss" → 1
    - None / empty / non-parseable → None
    """
    if raw is None:
        return None
    s = raw.strip().upper()
    if not s:
        return None

    # Numeric
    if s.isdigit():
        return int(s)

    # German position words (check before single-letter to handle L/M/R)
    if s in ("LINKS", "L"):
        return 1
    if s in ("MITTE", "M"):
        return 2
    if s in ("RECHTS", "R"):
        return 3
    if s in ("VOLL", "VOLLGESCHOSS"):
        return 1

    # Single letter (A-K, N-Q, S-Z — L/M/R handled above as German words)
    if len(s) == 1 and s.isalpha():
        return ord(s) - ord("A") + 1

    return None


async def update_building_dimensions(session, building_id) -> None:
    """Recompute floor_count / units_per_floor from actual ticket + unit_master data.

    Values only grow — never shrink existing dimensions.
    """
    from sqlalchemy import func, select

    from src.models.building import Building
    from src.models.ticket import Ticket
    from src.models.unit_master import UnitMaster

    # Get current building
    bld_result = await session.execute(select(Building).where(Building.id == building_id))
    building = bld_result.scalar_one_or_none()
    if not building:
        return

    current_fc = building.floor_count or 5
    current_upf = building.units_per_floor or 4

    # Max floor/position from tickets (only consider values > 0 to avoid noise)
    t_stmt = select(
        func.max(Ticket.floor),
        func.max(Ticket.position),
    ).where(
        Ticket.building_id == building_id,
        Ticket.floor > 0,  # Exclude floor=0 noise from unparseable IDs
    )
    t_result = await session.execute(t_stmt)
    t_row = t_result.one()
    max_floor_t = t_row[0] or 0
    max_pos_t = t_row[1] or 0

    # Also get max position for floor=0 tickets (these are real ground floor units)
    t0_stmt = select(func.max(Ticket.position)).where(
        Ticket.building_id == building_id,
        Ticket.floor == 0,
        Ticket.position.isnot(None),
    )
    t0_result = await session.execute(t0_stmt)
    max_pos_t0 = t0_result.scalar() or 0
    max_pos_t = max(max_pos_t, max_pos_t0)

    # Max floor/position from unit_master
    um_stmt = select(
        func.max(UnitMaster.floor_normalized),
        func.max(UnitMaster.position_normalized),
    ).where(UnitMaster.building_erp_id == building.erp_id)
    if building.org_id:
        um_stmt = um_stmt.where(UnitMaster.org_id == building.org_id)
    um_result = await session.execute(um_stmt)
    um_row = um_result.one()
    max_floor_um = um_row[0] or 0
    max_pos_um = um_row[1] or 0

    # Take the max across all sources (floor_count = max_floor + 1 since it's 0-indexed)
    actual_fc = max(max_floor_t, max_floor_um) + 1
    actual_upf = max(max_pos_t, max_pos_um)

    new_fc = max(current_fc, actual_fc)
    new_upf = max(current_upf, actual_upf)

    if new_fc != current_fc or new_upf != current_upf:
        building.floor_count = new_fc
        building.units_per_floor = new_upf


def _parse_simple_unit_number(num_str: str) -> tuple[int, int]:
    """Parse a simple numeric unit number into (floor, position).

    - 101 → floor 1, position 1
    - 0501 → floor 5, position 1
    - 05 → floor 0, position 5
    - 42 → floor 0, position 0 (too large for position, ambiguous)

    Returns (0, 0) when the number can't be reliably decoded into floor/position.
    """
    try:
        unit_num = int(num_str)
    except ValueError:
        return 0, 0

    if unit_num >= 100:
        floor = unit_num // 100
        position = unit_num % 100
        if position == 0:
            position = 1
        # Sanity check: reject unreasonable values
        if floor > _MAX_FLOOR or position > _MAX_POS:
            return 0, 0
        return floor, position

    if unit_num <= 0:
        return 0, 0

    # Small numbers: treat as position on ground floor, but cap
    if unit_num > _MAX_POS:
        return 0, 0

    return 0, unit_num


def parse_unit_position(unit_id: str, floor_count: int, units_per_floor: int) -> tuple[int, int]:
    """
    Parse unit_id to extract floor and position.

    Supports formats like:
    - "101" -> floor 1, position 1
    - "EG-02" -> floor 0 (ground), position 2
    - "2.3" -> floor 2, position 3
    - "B1-01" -> basement floor -1, position 1
    - "0815.01.0501" -> composite ERP (last segment 0501 -> floor 5, pos 1)
    - "10042-01-005" -> composite ERP (last segment 005 -> floor 0, pos 5)
    - "U-7700-101" -> prefixed (last segment 101 -> floor 1, pos 1)
    - "ME-00101" -> prefixed (strip prefix -> 00101 -> floor 1, pos 1)
    - "MUC-01-U05" -> prefixed (last segment U05 -> 05 -> floor 0, pos 5)
    """
    if not unit_id:
        return 0, 0

    unit_clean = unit_id.upper().strip()

    # Strip trailing .00 / .0 (ERP float exports like "102.00" → "102")
    if "." in unit_clean:
        try:
            f = float(unit_clean)
            if f == int(f):
                unit_clean = str(int(f))
        except ValueError:
            pass

    # Handle basement (B1, B2, etc.)
    if unit_clean.startswith("B") and len(unit_clean) >= 2 and unit_clean[1].isdigit():
        try:
            parts = unit_clean[1:].split("-")
            basement_level = int(parts[0])
            position = int(parts[1]) if len(parts) > 1 else 1
            return -basement_level, position
        except (ValueError, IndexError):
            pass

    # Handle ground floor (EG)
    if unit_clean.startswith("EG"):
        try:
            parts = unit_clean.split("-")
            position = int(parts[1]) if len(parts) > 1 else 1
            return 0, position
        except (ValueError, IndexError):
            pass

    # Composite dot-separated IDs (3+ parts): building.group.unit
    # e.g. "0815.01.0501" → last segment "0501" → floor 5, pos 1
    if "." in unit_clean:
        dot_parts = unit_clean.split(".")
        if len(dot_parts) >= 3:
            return _parse_simple_unit_number(dot_parts[-1])
        # Two-part dot notation
        if len(dot_parts) == 2:
            try:
                left_val = int(dot_parts[0])
                right_val = int(dot_parts[1])
                # If left >= 100, it's a unit number with subunit (e.g. "502.01")
                # Parse the left part as the unit number, ignore subunit
                if left_val >= 100:
                    return _parse_simple_unit_number(dot_parts[0])
                # Otherwise, it's floor.position (e.g. "2.3")
                return left_val, right_val
            except (ValueError, IndexError):
                pass

    # Split on dashes for further analysis
    dash_parts = unit_clean.split("-")

    # Composite dash-separated IDs (3+ parts): building-group-unit or prefix-building-unit
    # e.g. "10042-01-005" → last "005", "U-7700-101" → last "101", "MUC-01-U05" → last "U05"
    if len(dash_parts) >= 3:
        last = dash_parts[-1]
        # Strip non-numeric prefix from last segment (e.g. "U05" → "05")
        num_match = re.search(r"\d+$", last)
        if num_match:
            return _parse_simple_unit_number(num_match.group())
        return 0, 0

    # Two-part dash: could be "prefix-NNNNN" (e.g. "ME-00101") or simple "3-2"
    if len(dash_parts) == 2:
        left, right = dash_parts
        # If left is non-numeric prefix (ME, U, etc.), parse right as unit number
        if not left.isdigit():
            num_match = re.search(r"\d+$", right)
            if num_match:
                return _parse_simple_unit_number(num_match.group())
            return 0, 0
        # Both parts are numeric
        try:
            l_val, r_val = int(left), int(right)
            # If either part is >= 100, it's a building-apartment format (e.g. "202-501")
            # Parse the right part as the unit number
            if l_val >= 100 or r_val >= 100:
                return _parse_simple_unit_number(right)
            # Simple format: "3-2" → floor 3, position 2
            return l_val, r_val
        except ValueError:
            pass

    # Pure numeric (e.g. "101", "302", "42")
    return _parse_simple_unit_number(unit_clean)
