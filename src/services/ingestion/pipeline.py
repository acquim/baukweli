"""Ingestion pipeline orchestrating CSV processing, NLP, and persistence."""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import BinaryIO

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.building import Building
from src.models.raw_ticket import RawTicket
from src.models.ticket import Ticket, TicketStatus
from src.services.csv_handler.column_maps import ERPSystem
from src.services.csv_handler.processor import CSVProcessingResult, process_csv
from src.services.ghost_detector.detector import (
    GhostDetectionResult,
    TicketData,
    detect_ghost_ticket,
)
from src.services.nlp.normalizer import normalize_category
from src.services.nlp.pii_redactor import redact_pii_batch
from src.utils.datetime_parser import parse_datetime_flexible
from src.utils.hashing import compute_content_hash

_log = logging.getLogger(__name__)


@dataclass
class IngestionStats:
    """Statistics from an ingestion run."""

    total_rows: int
    valid_rows: int
    new_tickets: int
    duplicate_tickets: int
    ghost_tickets: int
    new_buildings: int
    errors: list[str]
    erp_system: str


@dataclass
class ProcessedTicket:
    """A ticket ready for database insertion."""

    raw_data: dict
    building_id: str
    unit_id: str | None
    description_raw: str
    description_clean: str
    category_raw: str | None
    category_normalized: str
    created_at: datetime
    content_hash: str
    ghost_result: GhostDetectionResult | None = None


async def run_ingestion_pipeline(
    session: AsyncSession,
    file: BinaryIO | bytes,
    force_erp: ERPSystem | None = None,
    org_id: uuid.UUID | None = None,
    custom_mapping: dict[str, str] | None = None,
    pre_parsed_rows: list[dict[str, str | None]] | None = None,
    erp_system_override: str | None = None,
) -> IngestionStats:
    """
    Run the full ingestion pipeline for a CSV file or pre-parsed rows.

    Steps:
    1. Process CSV (detect encoding, delimiter, schema) — or use pre-parsed rows
    2. Create/lookup buildings
    3. Deduplicate by content hash
    4. Normalize categories
    5. Redact PII
    6. Detect ghost tickets
    7. Persist to database

    Args:
        session: Async database session
        file: CSV file content
        force_erp: Override ERP system detection
        org_id: Organization ID for multi-tenancy
        custom_mapping: Custom column mapping for unknown schemas
        pre_parsed_rows: Pre-parsed rows (e.g. from XML parser) — skips CSV processing
        erp_system_override: ERP system label when using pre_parsed_rows

    Returns:
        IngestionStats with processing summary
    """
    # Step 0: Archive original file to audit vault
    if isinstance(file, bytes) and file and org_id:
        try:
            from src.services.audit_vault import get_vault_backend

            vault = get_vault_backend()
            vault_key = await vault.store(
                file_bytes=file,
                org_id=str(org_id),
                filename="upload.csv",
            )
            _log.info("Archived upload to vault: %s", vault_key)
        except Exception as exc:
            _log.warning("Vault archival failed (non-fatal): %s", exc)

    # Step 1: Process CSV (or use pre-parsed rows)
    if pre_parsed_rows is not None:
        # Skip CSV processing — rows already parsed (e.g. from XML)
        csv_result = CSVProcessingResult(
            rows=pre_parsed_rows,
            erp_system=ERPSystem(erp_system_override) if erp_system_override else ERPSystem.UNKNOWN,
            encoding="n/a",
            delimiter="n/a",
            total_rows=len(pre_parsed_rows),
            valid_rows=len(pre_parsed_rows),
            errors=[],
        )
    else:
        csv_result = process_csv(file, force_erp=force_erp, custom_mapping=custom_mapping)

    if not csv_result.rows:
        return IngestionStats(
            total_rows=csv_result.total_rows,
            valid_rows=0,
            new_tickets=0,
            duplicate_tickets=0,
            ghost_tickets=0,
            new_buildings=0,
            errors=csv_result.errors or ["No valid rows found"],
            erp_system=csv_result.erp_system.value,
        )

    errors = list(csv_result.errors)
    new_buildings = 0
    new_tickets = 0
    duplicate_tickets = 0
    ghost_tickets = 0

    # Step 2: Extract descriptions for batch PII redaction
    descriptions = [row.get("description") or "" for row in csv_result.rows]
    redacted_descriptions = redact_pii_batch(descriptions)

    # Step 3: Process each row
    processed_tickets: list[ProcessedTicket] = []
    building_cache: dict[str, uuid.UUID] = {}

    for i, row in enumerate(csv_result.rows):
        try:
            # Get or create building
            building_erp_id = row.get("building_id")
            if not building_erp_id:
                errors.append(f"Row {i + 2}: Missing building_id")
                continue

            if building_erp_id not in building_cache:
                # Look up existing building
                stmt = select(Building).where(Building.erp_id == building_erp_id)
                result = await session.execute(stmt)
                building = result.scalar_one_or_none()

                if not building:
                    # Create new building
                    building = Building(
                        erp_id=building_erp_id,
                        address=row.get("address") or f"Unknown - {building_erp_id}",
                        org_id=org_id,
                    )
                    session.add(building)
                    await session.flush()
                    new_buildings += 1

                building_cache[building_erp_id] = building.id

            # Normalize category
            description_raw = row.get("description") or ""
            category_raw = row.get("category")
            category_normalized = normalize_category(description_raw, category_raw)

            # Parse date
            date_str = row.get("created_at") or ""
            created_at = parse_datetime_flexible(date_str)

            # Compute content hash for deduplication
            content_hash = compute_content_hash(
                {
                    "building_id": building_erp_id,
                    "unit_id": row.get("unit_id"),
                    "description": description_raw,
                }
            )

            processed_tickets.append(
                ProcessedTicket(
                    raw_data=dict(row),
                    building_id=building_erp_id,
                    unit_id=row.get("unit_id"),
                    description_raw=description_raw,
                    description_clean=redacted_descriptions[i],
                    category_raw=category_raw,
                    category_normalized=category_normalized.value,
                    created_at=created_at,
                    content_hash=content_hash,
                )
            )

        except Exception as e:
            errors.append(f"Row {i + 2}: {e!s}")

    # Step 4: Check for duplicates and prepare ghost detection
    existing_hashes_stmt = select(Ticket.content_hash).where(
        Ticket.content_hash.in_([pt.content_hash for pt in processed_tickets])
    )
    result = await session.execute(existing_hashes_stmt)
    existing_hashes = {row[0] for row in result.fetchall()}

    # Filter out duplicates
    new_processed = [pt for pt in processed_tickets if pt.content_hash not in existing_hashes]
    duplicate_tickets = len(processed_tickets) - len(new_processed)

    # Step 5: Get historical tickets for ghost detection
    if new_processed:
        # Get all building IDs we're working with
        building_ids = list(
            {building_cache[pt.building_id] for pt in new_processed if pt.building_id in building_cache}
        )

        # Fetch building metadata for riser correlation
        building_meta_stmt = select(Building).where(Building.id.in_(building_ids))
        building_meta_result = await session.execute(building_meta_stmt)
        building_meta = {
            b.id: (b.floor_count or 5, b.units_per_floor or 4)
            for b in building_meta_result.scalars()
        }

        # Fetch historical tickets for ghost detection
        historical_stmt = select(Ticket).where(Ticket.building_id.in_(building_ids))
        historical_result = await session.execute(historical_stmt)
        historical_tickets = [
            TicketData(
                id=t.id,
                building_id=t.building_id,
                unit_id=t.unit_id,
                category=t.category,
                description=t.description_clean,
                created_at=t.ticket_created_at,
                floor_count=building_meta.get(t.building_id, (5, 4))[0],
                units_per_floor=building_meta.get(t.building_id, (5, 4))[1],
            )
            for t in historical_result.scalars()
        ]

        # Step 6: Create tickets and detect ghosts
        for pt in new_processed:
            building_uuid = building_cache.get(pt.building_id)
            if not building_uuid:
                continue

            # Create new ticket (without ghost info first)
            ticket = Ticket(
                building_id=building_uuid,
                raw_text=pt.description_raw,
                description_clean=pt.description_clean,
                category_raw=pt.category_raw,
                category=pt.category_normalized,
                unit_id=pt.unit_id,
                status=TicketStatus.DETECTED,
                ticket_created_at=pt.created_at,
                content_hash=pt.content_hash,
                org_id=org_id,
            )
            session.add(ticket)
            await session.flush()

            # Create raw ticket for immutable storage
            raw_ticket = RawTicket(
                source_system=csv_result.erp_system.value,
                source_id=pt.raw_data.get("ticket_id") or str(ticket.id),
                raw_data=pt.raw_data,
                raw_text=pt.description_raw,
                content_hash=pt.content_hash,
                org_id=org_id,
            )
            session.add(raw_ticket)

            # Detect ghost
            bld_fc, bld_upf = building_meta.get(building_uuid, (5, 4))
            ticket_data = TicketData(
                id=ticket.id,
                building_id=building_uuid,
                unit_id=pt.unit_id,
                category=pt.category_normalized,
                description=pt.description_clean,
                created_at=pt.created_at,
                floor_count=bld_fc,
                units_per_floor=bld_upf,
            )

            ghost_result = detect_ghost_ticket(ticket_data, historical_tickets)

            if ghost_result.is_ghost:
                ticket.is_ghost = True
                ticket.ghost_related_ids = {"related": ghost_result.related_ticket_ids}
                ghost_tickets += 1

            # Add to historical for subsequent ghost detection
            historical_tickets.append(ticket_data)
            new_tickets += 1

    await session.commit()

    return IngestionStats(
        total_rows=csv_result.total_rows,
        valid_rows=csv_result.valid_rows,
        new_tickets=new_tickets,
        duplicate_tickets=duplicate_tickets,
        ghost_tickets=ghost_tickets,
        new_buildings=new_buildings,
        errors=errors,
        erp_system=csv_result.erp_system.value,
    )


async def ingest_single_ticket(
    session: AsyncSession,
    building_erp_id: str,
    description: str,
    category_raw: str | None = None,
    unit_id: str | None = None,
    created_at: datetime | None = None,
    address: str | None = None,
    source_system: str = "api",
    org_id: uuid.UUID | None = None,
) -> tuple[Ticket, bool]:
    """
    Ingest a single ticket via API.

    Args:
        session: Database session
        building_erp_id: ERP building identifier
        description: Ticket description
        category_raw: Raw category from source
        unit_id: Optional unit identifier
        created_at: Ticket creation time
        address: Building address (for new buildings)
        source_system: Source system identifier

    Returns:
        Tuple of (created ticket, is_duplicate)
    """
    created_at = created_at or datetime.now(timezone.utc)

    # Get or create building
    stmt = select(Building).where(Building.erp_id == building_erp_id)
    result = await session.execute(stmt)
    building = result.scalar_one_or_none()

    if not building:
        building = Building(
            erp_id=building_erp_id,
            address=address or f"Unknown - {building_erp_id}",
            org_id=org_id,
        )
        session.add(building)
        await session.flush()

    # Compute hash and check for duplicate
    content_hash = compute_content_hash(
        {
            "building_id": building_erp_id,
            "unit_id": unit_id,
            "description": description,
        }
    )

    existing_stmt = select(Ticket).where(Ticket.content_hash == content_hash)
    existing_result = await session.execute(existing_stmt)
    existing = existing_result.scalar_one_or_none()

    if existing:
        return existing, True

    # Process ticket
    description_clean = redact_pii_batch([description])[0]
    category_normalized = normalize_category(description, category_raw)

    # Create ticket
    ticket = Ticket(
        building_id=building.id,
        raw_text=description,
        description_clean=description_clean,
        category_raw=category_raw,
        category=category_normalized.value,
        unit_id=unit_id,
        status=TicketStatus.DETECTED,
        ticket_created_at=created_at,
        content_hash=content_hash,
        org_id=org_id,
    )
    session.add(ticket)
    await session.flush()

    # Ghost detection
    historical_stmt = select(Ticket).where(Ticket.building_id == building.id)
    historical_result = await session.execute(historical_stmt)
    historical_tickets = [
        TicketData(
            id=t.id,
            building_id=t.building_id,
            unit_id=t.unit_id,
            category=t.category,
            description=t.description_clean,
            created_at=t.ticket_created_at,
        )
        for t in historical_result.scalars()
        if t.id != ticket.id
    ]

    ticket_data = TicketData(
        id=ticket.id,
        building_id=building.id,
        unit_id=unit_id,
        category=category_normalized.value,
        description=description_clean,
        created_at=created_at,
    )

    ghost_result = detect_ghost_ticket(ticket_data, historical_tickets)

    if ghost_result.is_ghost:
        ticket.is_ghost = True
        ticket.ghost_related_ids = {"related": ghost_result.related_ticket_ids}

    # Create raw ticket
    raw_ticket = RawTicket(
        source_system=source_system,
        source_id=str(ticket.id),
        raw_data={
            "building_id": building_erp_id,
            "description": description,
            "category": category_raw,
            "unit_id": unit_id,
        },
        raw_text=description,
        content_hash=content_hash,
        org_id=org_id,
    )
    session.add(raw_ticket)

    await session.commit()

    return ticket, False
