"""Ticket CRUD endpoints."""

import csv
import io
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.api.v1.schemas.bulk import (
    BulkStatusUpdateRequest,
    BulkStatusUpdateResponse,
    BulkVendorUpdateRequest,
    BulkVendorUpdateResponse,
)
from src.api.v1.schemas.ticket import (
    TicketDetailResponse,
    TicketListResponse,
    TicketResponse,
    TicketStatusEnum,
    TicketVendorUpdateRequest,
    TicketVendorUpdateResponse,
)
from src.core.auth import CaretakerUser, PMUser, ScopedOrg, require_tenant_user
from src.core.dependencies import DbSession
from src.models.audit_log import AuditLog
from src.models.building import Building
from src.models.inspection import Inspection
from src.models.ticket import Ticket, TicketStatus
from src.models.user import User
from src.models.vendor import Vendor
from src.services.ghost_detector.resolver import resolve_ghost_cluster_if_complete

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=TicketListResponse)
async def list_tickets(
    session: DbSession,
    scope: ScopedOrg,
    building_id: UUID | None = Query(None, description="Filter by building ID"),
    category: str | None = Query(None, description="Filter by normalized category"),
    is_ghost: bool | None = Query(None, description="Filter ghost tickets"),
    status: TicketStatusEnum | None = Query(None, description="Filter by status"),
    unit_id: str | None = Query(None, description="Filter by unit ID (use 'unassigned' for tickets with no unit)"),
    source_system: str | None = Query(None, description="Filter by source ERP system (e.g. casavi_tickets, haufe_axera)"),
    search: str | None = Query(None, description="Search in description or ERP ticket ID (case-insensitive)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
) -> TicketListResponse:
    """
    List tickets with optional filters.

    Supports pagination and filtering by building, category, ghost status, etc.
    The search parameter searches both description and ERP source ticket ID.
    """
    # Build query scoped to org
    query = select(Ticket).where(*scope.filter_for(Ticket))

    if building_id:
        query = query.where(Ticket.building_id == building_id)
    if category:
        query = query.where(Ticket.category == category)
    if is_ghost is not None:
        query = query.where(Ticket.is_ghost == is_ghost)
    if status:
        query = query.where(Ticket.status == TicketStatus(status.value))
    if unit_id:
        if unit_id == "unassigned":
            query = query.where(Ticket.unit_id.is_(None))
        else:
            query = query.where(Ticket.unit_id == unit_id)
    if source_system:
        query = query.where(Ticket.source_system == source_system)
    if search:
        query = query.where(
            Ticket.description_clean.ilike(f"%{search}%")
            | Ticket.source_id.ilike(f"%{search}%")
        )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Ticket.ticket_created_at.desc()).offset(offset).limit(page_size)

    # Execute query
    result = await session.execute(query)
    tickets = result.scalars().all()

    # Calculate total pages
    total_pages = (total + page_size - 1) // page_size

    return TicketListResponse(
        items=[TicketResponse.model_validate(t) for t in tickets],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/export")
async def export_tickets(
    session: DbSession,
    scope: ScopedOrg,
    current_user: PMUser,
    building_id: UUID | None = Query(None),
    category: str | None = Query(None),
    is_ghost: bool | None = Query(None),
    status: TicketStatusEnum | None = Query(None),
):
    """Export tickets as CSV with the same filters as list_tickets."""
    query = (
        select(Ticket)
        .outerjoin(Building, Ticket.building_id == Building.id)
        .where(*scope.filter_for(Ticket))
    )

    if building_id:
        query = query.where(Ticket.building_id == building_id)
    if category:
        query = query.where(Ticket.category == category)
    if is_ghost is not None:
        query = query.where(Ticket.is_ghost == is_ghost)
    if status:
        query = query.where(Ticket.status == TicketStatus(status.value))

    query = query.order_by(Ticket.ticket_created_at.desc())
    result = await session.execute(query)
    tickets = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "source_id", "source_system", "building_id", "category", "status", "is_ghost",
        "description", "unit_id", "vendor_id", "created_at",
    ])
    for t in tickets:
        writer.writerow([
            str(t.id), t.source_id or "", t.source_system or "",
            str(t.building_id), t.category, t.status.value,
            t.is_ghost, t.description_clean[:200], t.unit_id,
            str(t.vendor_id) if t.vendor_id else "",
            t.ticket_created_at.isoformat() if t.ticket_created_at else "",
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=tickets_export.csv"},
    )


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
async def get_ticket(
    session: DbSession,
    scope: ScopedOrg,
    ticket_id: UUID,
) -> TicketDetailResponse:
    """Get a single ticket by ID with building details."""
    query = (
        select(Ticket)
        .options(selectinload(Ticket.building))
        .where(Ticket.id == ticket_id, *scope.filter_for(Ticket))
    )

    result = await session.execute(query)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    response = TicketDetailResponse.model_validate(ticket)
    if ticket.building:
        response.building_erp_id = ticket.building.erp_id
        response.building_address = ticket.building.address

    # Resolve last inspection info for stale state detection
    last_inspection_query = (
        select(Inspection)
        .where(Inspection.ticket_id == ticket_id)
        .order_by(Inspection.created_at.desc())
        .limit(1)
    )
    insp_result = await session.execute(last_inspection_query)
    last_inspection = insp_result.scalar_one_or_none()

    if last_inspection:
        response.last_inspected_at = last_inspection.created_at
        if last_inspection.inspector_id:
            user_result = await session.execute(
                select(User).where(User.id == last_inspection.inspector_id)
            )
            user = user_result.scalar_one_or_none()
            if user:
                response.last_inspected_by = user.name or user.email

    return response


@router.get("/building/{building_id}", response_model=TicketListResponse)
async def get_tickets_by_building(
    session: DbSession,
    scope: ScopedOrg,
    building_id: UUID,
    is_ghost: bool | None = Query(None, description="Filter ghost tickets"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> TicketListResponse:
    """Get all tickets for a specific building."""
    # Verify building exists and belongs to org
    building_query = select(Building).where(
        Building.id == building_id, *scope.filter_for(Building)
    )
    building_result = await session.execute(building_query)
    building = building_result.scalar_one_or_none()

    if not building:
        raise HTTPException(status_code=404, detail="Building not found")

    # Build ticket query
    query = select(Ticket).where(
        Ticket.building_id == building_id, *scope.filter_for(Ticket)
    )

    if is_ghost is not None:
        query = query.where(Ticket.is_ghost == is_ghost)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Apply pagination and ordering
    offset = (page - 1) * page_size
    query = query.order_by(Ticket.ticket_created_at.desc()).offset(offset).limit(page_size)

    result = await session.execute(query)
    tickets = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return TicketListResponse(
        items=[TicketResponse.model_validate(t) for t in tickets],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/{ticket_id}/status")
async def update_ticket_status(
    session: DbSession,
    current_user: CaretakerUser,
    ticket_id: UUID,
    status: TicketStatusEnum,
) -> TicketResponse:
    """Update a ticket's status with transition validation."""
    require_tenant_user(current_user)
    query = select(Ticket).where(
        Ticket.id == ticket_id, Ticket.org_id == current_user.org_id
    )
    result = await session.execute(query)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    new_status = TicketStatus(status.value)

    # Validate status transition
    from src.services.verification import VALID_TRANSITIONS
    allowed = VALID_TRANSITIONS.get(ticket.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid transition: {ticket.status.value} → {new_status.value}",
        )

    ticket.status = new_status

    # Auto-create verification task when moving to WORK_DONE
    if new_status == TicketStatus.WORK_DONE:
        try:
            from src.services.verification import create_verification_task
            await create_verification_task(session, ticket, current_user.org_id, current_user.id)
        except Exception:
            pass  # Task creation failure must not block status update

    # Resolve ghost cluster when status moves to INSPECTED, VERIFIED, or RESOLVED
    if ticket.is_ghost and status.value in ("inspected", "verified", "resolved"):
        await resolve_ghost_cluster_if_complete(session, ticket, current_user.org_id)

    # Refresh building risk score
    try:
        from src.services.risk_predictor import refresh_building_risk
        await refresh_building_risk(session, ticket.building_id)
    except Exception:
        pass  # Risk refresh failure must not block status update

    await session.commit()
    await session.refresh(ticket)

    return TicketResponse.model_validate(ticket)


@router.patch("/{ticket_id}/vendor", response_model=TicketVendorUpdateResponse)
async def update_ticket_vendor(
    session: DbSession,
    current_user: PMUser,
    ticket_id: UUID,
    request: TicketVendorUpdateRequest,
) -> TicketVendorUpdateResponse:
    """Assign or unassign a vendor from a ticket."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    query = select(Ticket).where(Ticket.id == ticket_id, Ticket.org_id == org_id)
    result = await session.execute(query)
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    warning: str | None = None
    vendor_name: str | None = None

    if request.vendor_id is not None:
        # Validate vendor exists in same org
        vendor_result = await session.execute(
            select(Vendor).where(Vendor.id == request.vendor_id, Vendor.org_id == org_id)
        )
        vendor = vendor_result.scalar_one_or_none()
        if not vendor:
            raise HTTPException(status_code=404, detail="Vendor not found")

        vendor_name = vendor.name

        # Check if vendor is blocked for this ticket's category
        if vendor.vendor_status == "blocked":
            blocked_cats = vendor.blocked_categories or []
            if not blocked_cats or ticket.category in blocked_cats:
                warning = f"Vendor '{vendor.name}' is blocked for category {ticket.category}"

        ticket.vendor_id = vendor.id

        # Audit log
        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=current_user.id,
            action="vendor_assigned",
            details={"vendor_id": str(vendor.id), "vendor_name": vendor.name},
        ))
    else:
        # Unassign vendor
        old_vendor_id = ticket.vendor_id
        ticket.vendor_id = None

        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=current_user.id,
            action="vendor_unassigned",
            details={"previous_vendor_id": str(old_vendor_id) if old_vendor_id else None},
        ))

    await session.flush()

    return TicketVendorUpdateResponse(
        ticket_id=ticket.id,
        vendor_id=ticket.vendor_id,
        vendor_name=vendor_name,
        warning=warning,
    )


# ---------------------------------------------------------------------------
# Bulk Operations
# ---------------------------------------------------------------------------


@router.post("/bulk/status", response_model=BulkStatusUpdateResponse)
async def bulk_update_status(
    session: DbSession,
    current_user: PMUser,
    request: BulkStatusUpdateRequest,
) -> BulkStatusUpdateResponse:
    """Batch status update for multiple tickets (max 100)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    result = await session.execute(
        select(Ticket).where(
            Ticket.id.in_(request.ticket_ids),
            Ticket.org_id == org_id,
        )
    )
    tickets = {t.id: t for t in result.scalars().all()}

    updated = 0
    errors: list[str] = []

    for tid in request.ticket_ids:
        ticket = tickets.get(tid)
        if not ticket:
            errors.append(f"Ticket {tid} not found")
            continue
        ticket.status = TicketStatus(request.status.value)
        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=current_user.id,
            action="status_changed",
            details={"new_status": request.status.value, "bulk": True},
        ))
        updated += 1

    # Refresh risk scores for affected buildings
    try:
        from src.services.risk_predictor import refresh_building_risk
        for bid in {t.building_id for t in tickets.values()}:
            try:
                await refresh_building_risk(session, bid)
            except Exception:
                pass
    except Exception:
        pass  # Risk refresh failure must not block bulk update

    await session.flush()
    return BulkStatusUpdateResponse(updated_count=updated, errors=errors)


@router.post("/bulk/vendor", response_model=BulkVendorUpdateResponse)
async def bulk_update_vendor(
    session: DbSession,
    current_user: PMUser,
    request: BulkVendorUpdateRequest,
) -> BulkVendorUpdateResponse:
    """Batch vendor reassignment for multiple tickets (max 100)."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    # Validate vendor if provided
    vendor = None
    if request.vendor_id:
        vendor_result = await session.execute(
            select(Vendor).where(Vendor.id == request.vendor_id, Vendor.org_id == org_id)
        )
        vendor = vendor_result.scalar_one_or_none()
        if not vendor:
            raise HTTPException(status_code=404, detail="Vendor not found")

    result = await session.execute(
        select(Ticket).where(
            Ticket.id.in_(request.ticket_ids),
            Ticket.org_id == org_id,
        )
    )
    tickets = {t.id: t for t in result.scalars().all()}

    updated = 0
    errors: list[str] = []
    warnings: list[str] = []

    for tid in request.ticket_ids:
        ticket = tickets.get(tid)
        if not ticket:
            errors.append(f"Ticket {tid} not found")
            continue

        if vendor and vendor.vendor_status == "blocked":
            blocked_cats = vendor.blocked_categories or []
            if not blocked_cats or ticket.category in blocked_cats:
                warnings.append(
                    f"Vendor '{vendor.name}' is blocked for ticket {tid} (category: {ticket.category})"
                )

        ticket.vendor_id = request.vendor_id
        session.add(AuditLog(
            ticket_id=ticket.id,
            user_id=current_user.id,
            action="vendor_assigned" if request.vendor_id else "vendor_unassigned",
            details={
                "vendor_id": str(request.vendor_id) if request.vendor_id else None,
                "bulk": True,
            },
        ))
        updated += 1

    await session.flush()
    return BulkVendorUpdateResponse(
        updated_count=updated,
        errors=errors,
        warnings=warnings,
    )


