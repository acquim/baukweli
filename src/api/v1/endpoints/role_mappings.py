"""Role mapping CRUD endpoints — per-tenant IdP group → Baukweli role."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.api.v1.schemas.role_mapping import (
    RoleMappingCreateRequest,
    RoleMappingListResponse,
    RoleMappingResponse,
    RoleMappingUpdateRequest,
)
from src.core.auth import AdminUser, is_platform_user
from src.core.dependencies import DbSession
from src.models.role_mapping import RoleMapping
from src.models.user import UserRole

router = APIRouter(prefix="/role-mappings", tags=["role-mappings"])

_VALID_ROLES = {"admin", "pm", "caretaker", "auditor", "viewer"}


def _validate_role(role_str: str) -> UserRole:
    """Validate and return a UserRole from a string."""
    if role_str not in _VALID_ROLES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid role: {role_str}. Must be one of: {', '.join(sorted(_VALID_ROLES))}",
        )
    return UserRole(role_str)


@router.get("", response_model=RoleMappingListResponse)
async def list_role_mappings(
    session: DbSession,
    current_user: AdminUser,
    scope_org_id: UUID | None = Query(None, description="View another org (platform users only)"),
) -> RoleMappingListResponse:
    """List all group → role mappings for the current organization."""
    org_id = current_user.org_id
    if scope_org_id and is_platform_user(current_user):
        org_id = scope_org_id

    result = await session.execute(
        select(RoleMapping)
        .where(RoleMapping.org_id == org_id)
        .order_by(RoleMapping.external_group)
    )
    mappings = result.scalars().all()
    return RoleMappingListResponse(
        mappings=[RoleMappingResponse.model_validate(m) for m in mappings]
    )


@router.post("", response_model=RoleMappingResponse, status_code=201)
async def create_role_mapping(
    request: RoleMappingCreateRequest,
    session: DbSession,
    current_user: AdminUser,
) -> RoleMappingResponse:
    """Create a new group → role mapping."""
    role = _validate_role(request.role)

    mapping = RoleMapping(
        org_id=current_user.org_id,
        external_group=request.external_group,
        role=role,
    )
    session.add(mapping)

    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Mapping for group '{request.external_group}' already exists",
        )

    return RoleMappingResponse.model_validate(mapping)


@router.put("/{mapping_id}", response_model=RoleMappingResponse)
async def update_role_mapping(
    mapping_id: UUID,
    request: RoleMappingUpdateRequest,
    session: DbSession,
    current_user: AdminUser,
) -> RoleMappingResponse:
    """Update a role mapping with optimistic locking."""
    role = _validate_role(request.role)

    result = await session.execute(
        select(RoleMapping).where(
            RoleMapping.id == mapping_id,
            RoleMapping.org_id == current_user.org_id,
        )
    )
    mapping = result.scalar_one_or_none()

    if mapping is None:
        raise HTTPException(status_code=404, detail="Mapping not found")

    if mapping.version != request.version:
        raise HTTPException(
            status_code=409,
            detail="Mapping was modified by another user. Please refresh and try again.",
        )

    mapping.role = role
    mapping.version += 1
    await session.flush()

    return RoleMappingResponse.model_validate(mapping)


@router.delete("/{mapping_id}", status_code=204)
async def delete_role_mapping(
    mapping_id: UUID,
    session: DbSession,
    current_user: AdminUser,
) -> None:
    """Delete a group → role mapping."""
    result = await session.execute(
        select(RoleMapping).where(
            RoleMapping.id == mapping_id,
            RoleMapping.org_id == current_user.org_id,
        )
    )
    mapping = result.scalar_one_or_none()

    if mapping is None:
        raise HTTPException(status_code=404, detail="Mapping not found")

    await session.delete(mapping)
    await session.flush()
