"""FastAPI authentication dependencies."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.core.database import get_async_session
from src.models.organization import Organization
from src.models.role_mapping import RoleMapping
from src.models.user import User, UserRole

# Dev-mode default IDs
_DEV_ORG_ID = uuid.UUID("00000000-0000-4000-a000-000000000001")
_DEV_USER_ID = uuid.UUID("00000000-0000-4000-a000-000000000002")

_bearer_scheme = HTTPBearer(auto_error=False)


async def _get_or_create_dev_user(session: AsyncSession) -> User:
    """Get or create the dev-mode user + org for local development."""
    # Ensure default org exists
    result = await session.execute(
        select(Organization).where(Organization.id == _DEV_ORG_ID)
    )
    org = result.scalar_one_or_none()
    if org is None:
        org = Organization(
            id=_DEV_ORG_ID,
            name="Default Organization",
            slug="default",
        )
        session.add(org)
        await session.flush()

    # Ensure dev user exists
    result = await session.execute(
        select(User).where(User.id == _DEV_USER_ID)
    )
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            id=_DEV_USER_ID,
            auth0_sub="dev|local",
            email="dev@localhost",
            name="Dev User",
            role=UserRole.ADMIN,
            org_id=_DEV_ORG_ID,
            is_active=True,
        )
        session.add(user)
        await session.flush()

    # Ensure the relationship is loaded
    if user.organization is None:
        user.organization = org

    return user


async def _resolve_role(
    session: AsyncSession,
    org_id: uuid.UUID,
    idp_groups: list[str],
    idp_direct_role: str | None,
) -> UserRole:
    """Resolve a user's role using three-step fallback.

    1. If groups present: query role_mappings for org, pick highest-privilege match
    2. Else if direct role claim present: use it
    3. Else: VIEWER
    """
    if idp_groups:
        result = await session.execute(
            select(RoleMapping).where(
                RoleMapping.org_id == org_id,
                RoleMapping.external_group.in_(idp_groups),
            )
        )
        mappings = result.scalars().all()
        if mappings:
            # Pick the highest-privilege match (lowest _ROLE_LEVEL value)
            best = min(mappings, key=lambda m: _ROLE_LEVEL.get(m.role, 99))
            return best.role

    # Fallback to direct role claim
    if idp_direct_role:
        try:
            return UserRole(idp_direct_role)
        except ValueError:
            pass  # Invalid role string — fall through to VIEWER

    return UserRole.VIEWER


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_async_session),
) -> User:
    """Resolve the current authenticated user.

    When auth_enabled=False (local dev), returns a dev user.
    Otherwise, verifies the JWT and looks up / auto-provisions the user.
    """
    settings = get_settings()

    # Dev mode bypass
    if not settings.auth_enabled:
        return await _get_or_create_dev_user(session)

    # Auth required
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        from src.core.security import verify_token

        payload = verify_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth0_sub: str = payload.get("sub", "")
    if not auth0_sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing sub claim",
        )

    # Extract IdP claims for role resolution
    idp_groups: list[str] = payload.get("https://baukweli.com/groups", [])
    idp_direct_role_str: str | None = payload.get("https://baukweli.com/role")

    # Look up existing user
    result = await session.execute(
        select(User).where(User.auth0_sub == auth0_sub)
    )
    user = result.scalar_one_or_none()

    if user is None:
        # Auto-provision on first login
        email = payload.get("email", f"{auth0_sub}@unknown")
        name = payload.get("name") or payload.get("nickname") or email

        # Determine org from Auth0 org claim or default
        auth0_org_id = payload.get("org_id")
        if auth0_org_id:
            result = await session.execute(
                select(Organization).where(
                    Organization.auth0_org_id == auth0_org_id
                )
            )
            org = result.scalar_one_or_none()
        else:
            org = None

        if org is None:
            # Fall back to default org
            result = await session.execute(
                select(Organization).where(Organization.slug == "default")
            )
            org = result.scalar_one_or_none()

        if org is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No organization available for user provisioning",
            )

        resolved_role = await _resolve_role(
            session, org.id, idp_groups, idp_direct_role_str
        )

        user = User(
            auth0_sub=auth0_sub,
            email=email,
            name=name,
            role=resolved_role,
            org_id=org.id,
            is_active=True,
        )
        session.add(user)
        await session.flush()
        user.organization = org
    else:
        # Sync role from IdP on every login (IdP is source of truth)
        # Only update if groups or direct claim were actually provided
        if idp_groups or idp_direct_role_str:
            resolved_role = await _resolve_role(
                session, user.org_id, idp_groups, idp_direct_role_str
            )
            if user.role != resolved_role:
                user.role = resolved_role

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    # Update last login
    user.last_login_at = datetime.utcnow()

    return user


async def get_current_org(
    user: User = Depends(get_current_user),
) -> Organization:
    """Get the organization for the current user."""
    return user.organization


# Type aliases for dependency injection
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentOrg = Annotated[Organization, Depends(get_current_org)]


# --- RBAC enforcement ---

_ROLE_LEVEL: dict[UserRole, int] = {
    UserRole.ADMIN: 0,
    UserRole.PM: 1,
    UserRole.MANAGER: 1,       # deprecated, same level as PM
    UserRole.CARETAKER: 2,
    UserRole.INSPECTOR: 2,     # deprecated, same level as CARETAKER
    UserRole.AUDITOR: 3,
    UserRole.VIEWER: 4,
}


def require_role(minimum_role: UserRole):
    """Dependency factory: checks user has at least the given role level."""

    async def _check(user: User = Depends(get_current_user)) -> User:
        if _ROLE_LEVEL[user.role] > _ROLE_LEVEL[minimum_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {minimum_role.value} or higher.",
            )
        return user

    return _check


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
PMUser = Annotated[User, Depends(require_role(UserRole.PM))]
CaretakerUser = Annotated[User, Depends(require_role(UserRole.CARETAKER))]
AuditorUser = Annotated[User, Depends(require_role(UserRole.AUDITOR))]
# Deprecated aliases
ManagerUser = PMUser
InspectorUser = CaretakerUser
