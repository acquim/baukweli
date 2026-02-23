"""Evidence vault fact sheet generation.

Creates a structured JSON "Truth Certificate" for each completed inspection,
storing it in the audit vault as a permanent compliance record.
"""

import json
from datetime import datetime, timezone

from src.models.inspection import Inspection
from src.models.ticket import Ticket
from src.services.audit_vault import get_vault_backend


def _extract_moisture_readings(metadata: dict | None) -> list[dict]:
    """Extract moisture scan data from inspection metadata."""
    if not metadata:
        return []

    readings: list[dict] = []

    for key, value in metadata.items():
        # Check for moisture-related keys
        if "moisture" not in key.lower():
            continue

        if isinstance(value, dict):
            # Single point: {value: X, zone: Y}
            readings.append({"field": key, **value})
        elif isinstance(value, list):
            # Multiple points
            for point in value:
                if isinstance(point, dict):
                    readings.append({"field": key, **point})

    return readings


def build_fact_sheet(
    inspection: Inspection,
    ticket: Ticket,
    org_id: str,
) -> dict:
    """Build the structured fact sheet JSON."""
    moisture = _extract_moisture_readings(inspection.metadata_)

    # Build evidence integrity section from photo hashes
    photo_hashes = getattr(inspection, "photo_hashes", None) or {}
    evidence_integrity = None
    if photo_hashes:
        evidence_integrity = {
            "algorithm": "SHA-256",
            "photo_hashes": photo_hashes,
        }

    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "org_id": org_id,
        "inspection": {
            "id": str(inspection.id),
            "created_at": inspection.created_at.isoformat() if inspection.created_at else None,
            "inspector_id": str(inspection.inspector_id) if inspection.inspector_id else None,
            "notes": inspection.notes,
            "photo_count": len(inspection.photo_urls or []),
            "photo_urls": inspection.photo_urls or [],
            "photo_hashes": photo_hashes,
        },
        "ticket": {
            "id": str(ticket.id),
            "category": ticket.category,
            "building_id": str(ticket.building_id),
            "unit_id": ticket.unit_id,
            "is_ghost": ticket.is_ghost,
            "ghost_related_ids": ticket.ghost_related_ids,
            "description": ticket.description_clean,
            "status": ticket.status.value if hasattr(ticket.status, "value") else str(ticket.status),
        },
        "evidence": {
            "moisture_readings": moisture,
            "moisture_count": len(moisture),
            "metadata_keys": list((inspection.metadata_ or {}).keys()),
            "evidence_integrity": evidence_integrity,
        },
    }


async def generate_and_store_fact_sheet(
    inspection: Inspection,
    ticket: Ticket,
    org_id: str,
) -> str | None:
    """Generate and store a fact sheet in the audit vault.

    Returns the vault key, or None if storage fails.
    """
    fact_sheet = build_fact_sheet(inspection, ticket, org_id)
    content = json.dumps(fact_sheet, indent=2, default=str).encode("utf-8")

    vault = get_vault_backend()
    vault_key = await vault.store(
        file_bytes=content,
        org_id=org_id,
        filename=f"fact_sheet_{inspection.id}.json",
    )
    return vault_key
