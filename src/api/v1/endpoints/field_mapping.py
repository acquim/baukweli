"""Field mapping endpoints for fuzzy column matching."""

import csv
import io

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlalchemy import delete, select

from src.api.v1.schemas.field_mapping import (
    AnalyzeResponse,
    ConfirmMappingRequest,
    CustomMappingResponse,
    FuzzyMatchItem,
)
from src.core.auth import AdminUser
from src.core.dependencies import DbSession
from src.models.custom_column_mapping import CustomColumnMapping
from src.services.csv_handler.fuzzy_matcher import fuzzy_match_columns
from src.services.csv_handler.schema_detector import (
    detect_delimiter,
    detect_encoding,
    detect_erp_system,
)

router = APIRouter(prefix="/field-mapping", tags=["field-mapping"])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_csv_columns(
    current_user: AdminUser,
    file: UploadFile = File(...),
) -> AnalyzeResponse:
    """
    Upload a CSV and get fuzzy column mapping suggestions.

    Returns auto-mapped columns (>=85% confidence), columns needing
    confirmation (60-84%), and unmatched columns.
    """
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    encoding = detect_encoding(content)
    try:
        text = content.decode(encoding)
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    lines = text.splitlines()
    if not lines:
        raise HTTPException(status_code=400, detail="Empty file")

    delimiter = detect_delimiter(lines[:10])

    reader = csv.reader(io.StringIO(lines[0]), delimiter=delimiter)
    headers = next(reader, [])
    if not headers:
        raise HTTPException(status_code=400, detail="No headers found")

    erp_system = detect_erp_system(headers)
    result = fuzzy_match_columns(headers)

    return AnalyzeResponse(
        erp_system=erp_system.value,
        headers=headers,
        auto_mapped=[
            FuzzyMatchItem(
                source_column=m.source_column,
                canonical_field=m.canonical_field,
                confidence=m.confidence,
                matched_reference=m.matched_reference,
            )
            for m in result.auto_mapped
        ],
        needs_confirmation=[
            FuzzyMatchItem(
                source_column=m.source_column,
                canonical_field=m.canonical_field,
                confidence=m.confidence,
                matched_reference=m.matched_reference,
            )
            for m in result.needs_confirmation
        ],
        unmatched=result.unmatched,
    )


@router.post("/confirm", response_model=list[CustomMappingResponse])
async def confirm_mappings(
    session: DbSession,
    current_user: AdminUser,
    request: ConfirmMappingRequest,
) -> list[CustomMappingResponse]:
    """Save confirmed column mappings for the current organization."""
    created = []
    for entry in request.mappings:
        mapping = CustomColumnMapping(
            org_id=current_user.org_id,
            erp_system_hint=request.erp_system_hint,
            source_column=entry.source_column,
            canonical_field=entry.canonical_field,
            confidence=100,
            confirmed_by=current_user.id,
        )
        session.add(mapping)
        await session.flush()

        created.append(
            CustomMappingResponse(
                id=str(mapping.id),
                org_id=str(mapping.org_id),
                erp_system_hint=mapping.erp_system_hint,
                source_column=mapping.source_column,
                canonical_field=mapping.canonical_field,
                confidence=mapping.confidence,
                confirmed_by=str(mapping.confirmed_by) if mapping.confirmed_by else None,
                created_at=mapping.created_at.isoformat(),
            )
        )

    await session.commit()
    return created


@router.get("/custom", response_model=list[CustomMappingResponse])
async def list_custom_mappings(
    session: DbSession,
    current_user: AdminUser,
) -> list[CustomMappingResponse]:
    """List all custom column mappings for the current organization."""
    stmt = (
        select(CustomColumnMapping)
        .where(
            CustomColumnMapping.org_id == current_user.org_id,
            CustomColumnMapping.mapping_type == "ticket",
        )
        .order_by(CustomColumnMapping.created_at.desc())
    )
    result = await session.execute(stmt)
    mappings = result.scalars().all()

    return [
        CustomMappingResponse(
            id=str(m.id),
            org_id=str(m.org_id),
            erp_system_hint=m.erp_system_hint,
            source_column=m.source_column,
            canonical_field=m.canonical_field,
            confidence=m.confidence,
            confirmed_by=str(m.confirmed_by) if m.confirmed_by else None,
            created_at=m.created_at.isoformat(),
        )
        for m in mappings
    ]


@router.delete("/custom/{mapping_id}")
async def delete_custom_mapping(
    session: DbSession,
    current_user: AdminUser,
    mapping_id: str,
) -> dict[str, bool]:
    """Delete a custom column mapping."""
    stmt = delete(CustomColumnMapping).where(
        CustomColumnMapping.id == mapping_id,
        CustomColumnMapping.org_id == current_user.org_id,
    )
    result = await session.execute(stmt)
    await session.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Mapping not found")

    return {"deleted": True}
