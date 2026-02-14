"""SCIM 2.0 endpoints for user provisioning (RFC 7644)."""

import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.core.database import get_async_session
from src.core.scim_auth import get_scim_org
from src.models.organization import Organization
from src.models.user import User, UserRole

router = APIRouter(prefix="/scim/v2", tags=["scim"])

_SCIM_CONTENT_TYPE = "application/scim+json"

# Simple filter parser: supports 'attribute eq "value"'
_FILTER_PATTERN = re.compile(r'^(\w+)\s+eq\s+"([^"]*)"$')


def _scim_error(status_code: int, detail: str) -> JSONResponse:
    """Build a SCIM-compliant error response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "schemas": ["urn:ietf:params:scim:api:messages:2.0:Error"],
            "detail": detail,
            "status": str(status_code),
        },
        media_type=_SCIM_CONTENT_TYPE,
    )


def _user_to_scim(user: User, base_url: str) -> dict:
    """Convert a User ORM object to a SCIM User resource dict."""
    return {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "id": str(user.id),
        "externalId": user.external_id,
        "userName": user.email,
        "name": {"formatted": user.name, "familyName": None, "givenName": None}
        if user.name
        else None,
        "emails": [{"value": user.email, "type": "work", "primary": True}],
        "active": user.is_active,
        "meta": {
            "resourceType": "User",
            "created": user.created_at.isoformat() + "Z" if user.created_at else None,
            "lastModified": user.updated_at.isoformat() + "Z"
            if user.updated_at
            else None,
            "location": f"{base_url}/scim/v2/Users/{user.id}",
        },
    }


def _parse_filter(filter_str: str) -> tuple[str, str] | None:
    """Parse a simple SCIM filter like 'userName eq "foo@bar.com"'.

    Returns (attribute, value) or None if unparseable.
    """
    match = _FILTER_PATTERN.match(filter_str.strip())
    if not match:
        return None
    attr, value = match.group(1), match.group(2)
    if attr not in ("userName", "externalId"):
        return None
    return (attr, value)


# --- Discovery endpoints ---


@router.get("/ServiceProviderConfig")
async def get_service_provider_config(
    org: Organization = Depends(get_scim_org),
) -> JSONResponse:
    """SCIM Service Provider Configuration."""
    return JSONResponse(
        content={
            "schemas": [
                "urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"
            ],
            "patch": {"supported": True},
            "bulk": {"supported": False, "maxOperations": 0, "maxPayloadSize": 0},
            "filter": {"supported": True, "maxResults": 100},
            "changePassword": {"supported": False},
            "sort": {"supported": False},
            "etag": {"supported": False},
            "authenticationSchemes": [
                {
                    "type": "oauthbearertoken",
                    "name": "OAuth Bearer Token",
                    "description": "Authentication using a bearer token",
                }
            ],
        },
        media_type=_SCIM_CONTENT_TYPE,
    )


@router.get("/ResourceTypes")
async def get_resource_types(
    org: Organization = Depends(get_scim_org),
) -> JSONResponse:
    """SCIM Resource Types."""
    settings = get_settings()
    return JSONResponse(
        content=[
            {
                "schemas": [
                    "urn:ietf:params:scim:schemas:core:2.0:ResourceType"
                ],
                "id": "User",
                "name": "User",
                "endpoint": "/scim/v2/Users",
                "schema": "urn:ietf:params:scim:schemas:core:2.0:User",
                "meta": {
                    "resourceType": "ResourceType",
                    "location": f"{settings.scim_base_url}/scim/v2/ResourceTypes/User",
                },
            }
        ],
        media_type=_SCIM_CONTENT_TYPE,
    )


@router.get("/Schemas")
async def get_schemas(
    org: Organization = Depends(get_scim_org),
) -> JSONResponse:
    """SCIM Schemas."""
    return JSONResponse(
        content=[
            {
                "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Schema"],
                "id": "urn:ietf:params:scim:schemas:core:2.0:User",
                "name": "User",
                "description": "User Account",
                "attributes": [
                    {
                        "name": "userName",
                        "type": "string",
                        "required": True,
                        "uniqueness": "server",
                    },
                    {
                        "name": "name",
                        "type": "complex",
                        "required": False,
                        "subAttributes": [
                            {"name": "formatted", "type": "string", "required": False}
                        ],
                    },
                    {
                        "name": "emails",
                        "type": "complex",
                        "multiValued": True,
                        "required": False,
                    },
                    {"name": "active", "type": "boolean", "required": False},
                    {"name": "externalId", "type": "string", "required": False},
                ],
            }
        ],
        media_type=_SCIM_CONTENT_TYPE,
    )


# --- User CRUD ---


@router.get("/Users")
async def list_users(
    org: Organization = Depends(get_scim_org),
    session: AsyncSession = Depends(get_async_session),
    filter: str | None = Query(None),
    startIndex: int = Query(1, ge=1),
    count: int = Query(100, ge=1, le=100),
) -> JSONResponse:
    """List or search SCIM users."""
    settings = get_settings()
    stmt = select(User).where(User.org_id == org.id)

    if filter:
        parsed = _parse_filter(filter)
        if parsed is None:
            return _scim_error(400, f"Unsupported filter: {filter}")
        attr, value = parsed
        if attr == "userName":
            stmt = stmt.where(func.lower(User.email) == value.lower())
        elif attr == "externalId":
            stmt = stmt.where(User.external_id == value)

    # Total count (before pagination)
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar() or 0

    # Paginate (SCIM uses 1-based indexing)
    stmt = stmt.offset(startIndex - 1).limit(count).order_by(User.created_at)
    result = await session.execute(stmt)
    users = result.scalars().all()

    return JSONResponse(
        content={
            "schemas": [
                "urn:ietf:params:scim:api:messages:2.0:ListResponse"
            ],
            "totalResults": total,
            "startIndex": startIndex,
            "itemsPerPage": len(users),
            "Resources": [_user_to_scim(u, settings.scim_base_url) for u in users],
        },
        media_type=_SCIM_CONTENT_TYPE,
    )


@router.post("/Users", status_code=201)
async def create_user(
    request: dict,
    org: Organization = Depends(get_scim_org),
    session: AsyncSession = Depends(get_async_session),
) -> JSONResponse:
    """Create (provision) a SCIM user."""
    settings = get_settings()
    user_name = request.get("userName")
    if not user_name:
        return _scim_error(400, "userName is required")

    external_id = request.get("externalId")
    name_obj = request.get("name")
    name = name_obj.get("formatted") if name_obj and isinstance(name_obj, dict) else None
    active = request.get("active", True)

    # Check duplicate userName (email) in this org
    existing = await session.execute(
        select(User).where(
            func.lower(User.email) == user_name.lower(),
            User.org_id == org.id,
        )
    )
    if existing.scalar_one_or_none():
        return _scim_error(409, f"User with userName '{user_name}' already exists")

    # Check duplicate externalId in this org
    if external_id:
        existing = await session.execute(
            select(User).where(
                User.external_id == external_id,
                User.org_id == org.id,
            )
        )
        if existing.scalar_one_or_none():
            return _scim_error(
                409, f"User with externalId '{external_id}' already exists"
            )

    # Create user with SCIM-specific auth0_sub
    auth0_sub = f"scim|{external_id}" if external_id else f"scim|{uuid.uuid4()}"

    user = User(
        auth0_sub=auth0_sub,
        external_id=external_id,
        email=user_name,
        name=name,
        role=UserRole.VIEWER,
        org_id=org.id,
        is_active=active,
    )
    session.add(user)
    await session.flush()

    resource = _user_to_scim(user, settings.scim_base_url)
    return JSONResponse(
        status_code=201,
        content=resource,
        media_type=_SCIM_CONTENT_TYPE,
        headers={"Location": f"{settings.scim_base_url}/scim/v2/Users/{user.id}"},
    )


@router.get("/Users/{user_id}")
async def get_user(
    user_id: uuid.UUID,
    org: Organization = Depends(get_scim_org),
    session: AsyncSession = Depends(get_async_session),
) -> JSONResponse:
    """Get a single SCIM user."""
    settings = get_settings()
    result = await session.execute(
        select(User).where(User.id == user_id, User.org_id == org.id)
    )
    user = result.scalar_one_or_none()
    if not user:
        return _scim_error(404, "User not found")

    return JSONResponse(
        content=_user_to_scim(user, settings.scim_base_url),
        media_type=_SCIM_CONTENT_TYPE,
    )


@router.patch("/Users/{user_id}")
async def patch_user(
    user_id: uuid.UUID,
    request: dict,
    org: Organization = Depends(get_scim_org),
    session: AsyncSession = Depends(get_async_session),
) -> JSONResponse:
    """Update a SCIM user via PATCH operations.

    Handles both Azure AD format (no path, value is dict) and
    Okta format (path specified, value is scalar).
    """
    settings = get_settings()
    result = await session.execute(
        select(User).where(User.id == user_id, User.org_id == org.id)
    )
    user = result.scalar_one_or_none()
    if not user:
        return _scim_error(404, "User not found")

    operations = request.get("Operations", [])
    for op in operations:
        op_type = op.get("op", "").lower()
        if op_type != "replace":
            continue

        path = op.get("path")
        value = op.get("value")

        if path:
            # Okta format: {"op": "replace", "path": "active", "value": false}
            _apply_patch(user, path, value)
        elif isinstance(value, dict):
            # Azure AD format: {"op": "replace", "value": {"active": false}}
            for k, v in value.items():
                _apply_patch(user, k, v)

    await session.flush()

    return JSONResponse(
        content=_user_to_scim(user, settings.scim_base_url),
        media_type=_SCIM_CONTENT_TYPE,
    )


def _apply_patch(user: User, path: str, value) -> None:
    """Apply a single SCIM PATCH attribute to a User."""
    if path == "active":
        user.is_active = bool(value)
    elif path == "userName":
        user.email = str(value)
    elif path in ("name.formatted", "displayName"):
        user.name = str(value) if value else None
    elif path == "name" and isinstance(value, dict):
        user.name = value.get("formatted") or value.get("givenName")
    elif path == "externalId":
        user.external_id = str(value) if value else None


@router.delete("/Users/{user_id}", status_code=204)
async def delete_user(
    user_id: uuid.UUID,
    org: Organization = Depends(get_scim_org),
    session: AsyncSession = Depends(get_async_session),
) -> JSONResponse:
    """Soft-delete a SCIM user (set is_active=False)."""
    result = await session.execute(
        select(User).where(User.id == user_id, User.org_id == org.id)
    )
    user = result.scalar_one_or_none()
    if not user:
        return _scim_error(404, "User not found")

    user.is_active = False
    await session.flush()

    return JSONResponse(status_code=204, content=None, media_type=_SCIM_CONTENT_TYPE)
