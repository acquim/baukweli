"""Stable hashing utilities for deduplication."""

import hashlib
import json
from typing import Any


def compute_content_hash(data: dict[str, Any] | str) -> str:
    """
    Compute a stable SHA-256 hash for content deduplication.

    Args:
        data: Either a dictionary or string to hash

    Returns:
        Hex-encoded SHA-256 hash string
    """
    if isinstance(data, dict):
        # Sort keys for stable ordering
        normalized = json.dumps(data, sort_keys=True, ensure_ascii=False)
    else:
        normalized = str(data)

    # Normalize whitespace
    normalized = " ".join(normalized.split())

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def compute_ticket_hash(
    building_id: str,
    unit_id: str | None,
    description: str,
    category: str,
) -> str:
    """
    Compute a hash specific to ticket deduplication.

    Uses building, unit, description, and category to identify duplicates.

    Args:
        building_id: Building identifier
        unit_id: Optional unit identifier
        description: Ticket description text
        category: Normalized category

    Returns:
        Hex-encoded SHA-256 hash string
    """
    content = {
        "building_id": building_id,
        "unit_id": unit_id or "",
        "description": " ".join(description.lower().split()),
        "category": category,
    }
    return compute_content_hash(content)
