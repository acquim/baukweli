"""Unit ID parsing utility for extracting floor and position from unit identifiers."""


def parse_unit_position(unit_id: str, floor_count: int, units_per_floor: int) -> tuple[int, int]:
    """
    Parse unit_id to extract floor and position.

    Supports formats like:
    - "101" -> floor 1, position 1
    - "EG-02" -> floor 0 (ground), position 2
    - "2.3" -> floor 2, position 3
    - "B1-01" -> basement floor -1, position 1
    """
    if not unit_id:
        return 0, 0

    unit_clean = unit_id.upper().strip()

    # Handle basement (B1, B2, etc.)
    if unit_clean.startswith("B"):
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

    # Handle dot notation (2.3)
    if "." in unit_clean:
        try:
            parts = unit_clean.split(".")
            return int(parts[0]), int(parts[1])
        except (ValueError, IndexError):
            pass

    # Handle numeric (101 = floor 1, position 01)
    try:
        unit_num = int(unit_clean.split("-")[0] if "-" in unit_clean else unit_clean)
        if unit_num >= 100:
            floor = unit_num // 100
            position = unit_num % 100
            return floor, position if position > 0 else 1
        return 0, unit_num
    except ValueError:
        pass

    return 0, 0
