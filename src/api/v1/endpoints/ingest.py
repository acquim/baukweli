"""CSV and API ingestion endpoints."""

from fastapi import APIRouter, File, HTTPException, UploadFile

from src.api.v1.schemas.ingest import (
    APIIngestRequest,
    APIIngestResponse,
    CSVIngestResponse,
)
from src.core.auth import AdminUser, CurrentUser, ManagerUser
from src.core.dependencies import DbSession
from src.services.csv_handler.column_maps import ERPSystem
from src.services.ingestion.pipeline import ingest_single_ticket, run_ingestion_pipeline

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("/csv", response_model=CSVIngestResponse)
async def ingest_csv(
    session: DbSession,
    current_user: AdminUser,
    file: UploadFile = File(...),
    force_erp: str | None = None,
) -> CSVIngestResponse:
    """
    Upload and process a CSV file from ERP systems.

    Automatically detects:
    - File encoding (UTF-8, CP1252, Latin-1)
    - Delimiter (semicolon, comma, tab)
    - ERP system (Immoware24, Haufe)

    Returns processing statistics including ghost ticket detection.
    """
    # Validate file type
    if file.content_type and "csv" not in file.content_type.lower():
        # Also accept text/plain as some systems send that
        if "text" not in file.content_type.lower():
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type: {file.content_type}. Expected CSV.",
            )

    # Read file content
    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    # Parse force_erp parameter
    erp_override = None
    if force_erp:
        try:
            erp_override = ERPSystem(force_erp.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid ERP system: {force_erp}. Valid options: immoware24, haufe",
            )

    # Run ingestion pipeline
    try:
        stats = await run_ingestion_pipeline(
            session=session,
            file=content,
            force_erp=erp_override,
            org_id=current_user.org_id,
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Ingestion failed: {e!s}",
        )

    return CSVIngestResponse(
        success=stats.new_tickets > 0 or stats.duplicate_tickets > 0,
        total_rows=stats.total_rows,
        valid_rows=stats.valid_rows,
        new_tickets=stats.new_tickets,
        duplicate_tickets=stats.duplicate_tickets,
        ghost_tickets=stats.ghost_tickets,
        new_buildings=stats.new_buildings,
        erp_system=stats.erp_system,
        errors=stats.errors[:50],  # Limit errors returned
    )


@router.post("/api", response_model=APIIngestResponse)
async def ingest_api(
    session: DbSession,
    current_user: ManagerUser,
    request: APIIngestRequest,
) -> APIIngestResponse:
    """
    Ingest a single ticket via JSON API.

    For real-time integration with ERP systems.
    """
    try:
        ticket, is_duplicate = await ingest_single_ticket(
            session=session,
            building_erp_id=request.building_id,
            description=request.description,
            category_raw=request.category,
            unit_id=request.unit_id,
            created_at=request.created_at,
            address=request.address,
            source_system="api",
            org_id=current_user.org_id,
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Ingestion failed: {e!s}",
        )

    if is_duplicate:
        message = "Duplicate ticket found"
    elif ticket.is_ghost:
        message = "New ghost ticket created (recurring issue detected)"
    else:
        message = "New ticket created"

    return APIIngestResponse(
        success=True,
        ticket_id=str(ticket.id),
        is_duplicate=is_duplicate,
        is_ghost=ticket.is_ghost,
        category_normalized=ticket.category,
        message=message,
    )
