"""Inspection CRUD endpoints with multipart upload support."""

import json
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.inspection import (
    InspectionCreateRequest,
    InspectionDetailResponse,
    InspectionListResponse,
    InspectionResponse,
    InspectionUploadResponse,
)
from src.core.auth import CaretakerUser, ScopedOrg, require_tenant_user
from src.core.dependencies import DbSession
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.user import User
from src.services.file_upload import FileUploadHandler
from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete

router = APIRouter(prefix="/inspections", tags=["inspections"])


@router.post("", response_model=InspectionUploadResponse)
async def create_inspection(
    session: DbSession,
    current_user: CaretakerUser,
    ticket_id: UUID = Form(..., description="Associated ticket ID"),
    inspector_id: UUID | None = Form(None, description="Inspector UUID"),
    metadata: str = Form("{}", description="JSON metadata for the inspection"),
    notes: str | None = Form(None, description="Inspector notes"),
    latitude: float | None = Form(None, description="GPS latitude"),
    longitude: float | None = Form(None, description="GPS longitude"),
    geotag_accuracy: float | None = Form(None, description="GPS accuracy in meters"),
    inspection_type: str = Form("baseline", description="baseline or verification"),
    photos: list[UploadFile] = File(default=[], description="Inspection photos"),
) -> InspectionUploadResponse:
    """
    Create a new inspection with optional photo uploads.

    Supports multipart form data for file uploads.
    For verification inspections, computes delta against baseline.
    """
    require_tenant_user(current_user)

    # Verify ticket exists and belongs to org
    ticket_query = select(Ticket).where(
        Ticket.id == ticket_id, Ticket.org_id == current_user.org_id
    )
    ticket_result = await session.execute(ticket_query)
    ticket = ticket_result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Validate inspection type
    if inspection_type == "verification" and ticket.status != TicketStatus.WORK_DONE:
        raise HTTPException(
            status_code=422,
            detail="Verification inspections require ticket to be at WORK_DONE status",
        )

    # Parse metadata JSON
    try:
        metadata_dict = json.loads(metadata) if metadata else {}
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid metadata JSON")

    # Create inspection first to get ID
    inspection = Inspection(
        ticket_id=ticket_id,
        inspector_id=inspector_id,
        metadata_=metadata_dict,
        notes=notes,
        latitude=latitude,
        longitude=longitude,
        geotag_accuracy=geotag_accuracy,
        inspection_type=inspection_type,
        org_id=current_user.org_id,
    )
    session.add(inspection)
    await session.flush()  # Get the ID without committing

    # Upload photos
    uploaded_urls = []
    photo_hashes = {}
    if photos:
        handler = FileUploadHandler()
        for photo in photos:
            if photo.filename and photo.size and photo.size > 0:
                content = await photo.read()
                try:
                    url, sha256_hex = await handler.save_file(
                        file_content=content,
                        filename=photo.filename,
                        content_type=photo.content_type or "image/jpeg",
                        inspection_id=inspection.id,
                    )
                    uploaded_urls.append(url)
                    photo_hashes[url] = sha256_hex
                except ValueError:
                    # Log but don't fail the whole request
                    pass

    # Update inspection with photo URLs and hashes
    inspection.photo_urls = uploaded_urls
    inspection.photo_hashes = photo_hashes or None

    # Handle status update based on inspection type
    re_repair_required = False
    if inspection_type == "verification":
        # Fetch baseline inspections for delta computation
        baseline_result = await session.execute(
            select(Inspection).where(
                Inspection.ticket_id == ticket_id,
                Inspection.inspection_type == "baseline",
            )
        )
        baseline_inspections = list(baseline_result.scalars().all())

        from src.services.verification import compute_inspection_delta, create_re_repair_task
        delta = compute_inspection_delta(baseline_inspections, [inspection], ticket.category)

        if delta["meets_threshold"]:
            ticket.status = TicketStatus.VERIFIED
        else:
            # Keep at WORK_DONE, create re-repair task
            re_repair_required = True
            reason = f"Verification failed: {delta['delta']['verdict']}"
            if delta["delta"].get("moisture_change_pct") is not None:
                reason += f" (moisture change: {delta['delta']['moisture_change_pct']}%)"
            try:
                await create_re_repair_task(session, ticket, current_user.org_id, reason)
            except Exception:
                pass
    else:
        # Baseline inspection: move to INSPECTED
        ticket.status = TicketStatus.INSPECTED

    # Resolve ghost cluster if all members are now inspected/verified/resolved
    if ticket.is_ghost and ticket.status.value in ("inspected", "verified", "resolved"):
        await resolve_ghost_cluster_if_complete(session, ticket, current_user.org_id)

    # Refresh building risk score
    try:
        from src.services.risk_predictor import refresh_building_risk
        await refresh_building_risk(session, ticket.building_id)
    except Exception:
        pass  # Risk refresh failure must not block inspection creation

    await session.commit()
    await session.refresh(inspection)

    # Generate audit vault fact sheet (fire-and-forget)
    try:
        from src.services.audit_vault.fact_sheet import generate_and_store_fact_sheet

        await generate_and_store_fact_sheet(inspection, ticket, str(current_user.org_id))
    except Exception:
        pass  # Vault failure must not break inspection creation

    message = f"Inspection created with {len(uploaded_urls)} photos"
    if re_repair_required:
        message += " — re-repair required (verification failed)"

    return InspectionUploadResponse(
        inspection=InspectionResponse.model_validate(inspection),
        uploaded_photos=len(uploaded_urls),
        message=message,
    )


@router.post("/json", response_model=InspectionResponse)
async def create_inspection_json(
    session: DbSession,
    current_user: CaretakerUser,
    request: InspectionCreateRequest,
) -> InspectionResponse:
    """
    Create a new inspection via JSON body (without file upload).

    For verification inspections, computes delta against baseline.
    """
    require_tenant_user(current_user)

    # Verify ticket exists and belongs to org
    ticket_query = select(Ticket).where(
        Ticket.id == request.ticket_id, Ticket.org_id == current_user.org_id
    )
    ticket_result = await session.execute(ticket_query)
    ticket = ticket_result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Validate inspection type
    inspection_type = request.inspection_type
    if inspection_type == "verification" and ticket.status != TicketStatus.WORK_DONE:
        raise HTTPException(
            status_code=422,
            detail="Verification inspections require ticket to be at WORK_DONE status",
        )

    inspection = Inspection(
        ticket_id=request.ticket_id,
        inspector_id=request.inspector_id,
        metadata_=request.metadata_,
        notes=request.notes,
        latitude=request.latitude,
        longitude=request.longitude,
        geotag_accuracy=request.geotag_accuracy,
        inspection_type=inspection_type,
        org_id=current_user.org_id,
    )
    session.add(inspection)

    # Handle status update based on inspection type
    if inspection_type == "verification":
        await session.flush()
        baseline_result = await session.execute(
            select(Inspection).where(
                Inspection.ticket_id == request.ticket_id,
                Inspection.inspection_type == "baseline",
            )
        )
        baseline_inspections = list(baseline_result.scalars().all())

        from src.services.verification import compute_inspection_delta, create_re_repair_task
        delta = compute_inspection_delta(baseline_inspections, [inspection], ticket.category)

        if delta["meets_threshold"]:
            ticket.status = TicketStatus.VERIFIED
        else:
            reason = f"Verification failed: {delta['delta']['verdict']}"
            if delta["delta"].get("moisture_change_pct") is not None:
                reason += f" (moisture change: {delta['delta']['moisture_change_pct']}%)"
            try:
                await create_re_repair_task(session, ticket, current_user.org_id, reason)
            except Exception:
                pass
    else:
        # Baseline inspection
        ticket.status = TicketStatus.INSPECTED

    # Resolve ghost cluster if all members are now inspected/verified/resolved
    if ticket.is_ghost and ticket.status.value in ("inspected", "verified", "resolved"):
        await resolve_ghost_cluster_if_complete(session, ticket, current_user.org_id)

    # Refresh building risk score
    try:
        from src.services.risk_predictor import refresh_building_risk
        await refresh_building_risk(session, ticket.building_id)
    except Exception:
        pass  # Risk refresh failure must not block inspection creation

    await session.commit()
    await session.refresh(inspection)

    # Generate audit vault fact sheet (fire-and-forget)
    try:
        from src.services.audit_vault.fact_sheet import generate_and_store_fact_sheet

        await generate_and_store_fact_sheet(inspection, ticket, str(current_user.org_id))
    except Exception:
        pass  # Vault failure must not break inspection creation

    return InspectionResponse.model_validate(inspection)


@router.get("", response_model=InspectionListResponse)
async def list_inspections(
    session: DbSession,
    scope: ScopedOrg,
    ticket_id: UUID | None = Query(None, description="Filter by ticket ID"),
    inspector_id: UUID | None = Query(None, description="Filter by inspector ID"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
) -> InspectionListResponse:
    """
    List inspections with optional filters.
    """
    query = select(Inspection).where(*scope.filter_for(Inspection))

    if ticket_id:
        query = query.where(Inspection.ticket_id == ticket_id)
    if inspector_id:
        query = query.where(Inspection.inspector_id == inspector_id)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Inspection.created_at.desc()).offset(offset).limit(page_size)

    result = await session.execute(query)
    inspections = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return InspectionListResponse(
        items=[InspectionResponse.model_validate(i) for i in inspections],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/ticket/{ticket_id}", response_model=InspectionListResponse)
async def get_inspections_by_ticket(
    session: DbSession,
    scope: ScopedOrg,
    ticket_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> InspectionListResponse:
    """Get all inspections for a specific ticket."""
    # Verify ticket exists and belongs to org
    ticket_query = select(Ticket).where(
        Ticket.id == ticket_id, *scope.filter_for(Ticket)
    )
    ticket_result = await session.execute(ticket_query)
    ticket = ticket_result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    query = select(Inspection).where(
        Inspection.ticket_id == ticket_id, *scope.filter_for(Inspection)
    )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Inspection.created_at.desc()).offset(offset).limit(page_size)

    result = await session.execute(query)
    inspections = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return InspectionListResponse(
        items=[InspectionResponse.model_validate(i) for i in inspections],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{inspection_id}", response_model=InspectionDetailResponse)
async def get_inspection(
    session: DbSession,
    scope: ScopedOrg,
    inspection_id: UUID,
) -> InspectionDetailResponse:
    """Get a single inspection by ID with ticket details."""
    query = (
        select(Inspection)
        .options(selectinload(Inspection.ticket).selectinload(Ticket.building))
        .where(Inspection.id == inspection_id, *scope.filter_for(Inspection))
    )
    result = await session.execute(query)
    inspection = result.scalar_one_or_none()

    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")

    response = InspectionDetailResponse.model_validate(inspection)
    if inspection.ticket:
        response.ticket_category = inspection.ticket.category
        response.ticket_unit_id = inspection.ticket.unit_id
        response.building_id = inspection.ticket.building_id
        if inspection.ticket.building:
            response.building_address = inspection.ticket.building.address

    # Resolve inspector name
    if inspection.inspector_id:
        user_result = await session.execute(
            select(User).where(User.id == inspection.inspector_id)
        )
        user = user_result.scalar_one_or_none()
        if user:
            response.inspector_name = user.name or user.email

    return response


@router.post("/{inspection_id}/photos", response_model=InspectionResponse)
async def add_photos_to_inspection(
    session: DbSession,
    current_user: CaretakerUser,
    inspection_id: UUID,
    photos: list[UploadFile] = File(..., description="Photos to add"),
) -> InspectionResponse:
    """Add additional photos to an existing inspection."""
    require_tenant_user(current_user)
    query = select(Inspection).where(
        Inspection.id == inspection_id, Inspection.org_id == current_user.org_id
    )
    result = await session.execute(query)
    inspection = result.scalar_one_or_none()

    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")

    handler = FileUploadHandler()
    new_urls = []
    new_hashes = {}

    for photo in photos:
        if photo.filename and photo.size and photo.size > 0:
            content = await photo.read()
            try:
                url, sha256_hex = await handler.save_file(
                    file_content=content,
                    filename=photo.filename,
                    content_type=photo.content_type or "image/jpeg",
                    inspection_id=inspection.id,
                )
                new_urls.append(url)
                new_hashes[url] = sha256_hex
            except ValueError:
                pass

    # Append new URLs and hashes to existing
    existing_urls = inspection.photo_urls or []
    inspection.photo_urls = existing_urls + new_urls

    existing_hashes = inspection.photo_hashes or {}
    existing_hashes.update(new_hashes)
    inspection.photo_hashes = existing_hashes or None

    await session.commit()
    await session.refresh(inspection)

    return InspectionResponse.model_validate(inspection)
