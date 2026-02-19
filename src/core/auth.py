"""FastAPI authentication dependencies."""

import logging
import uuid
from datetime import datetime
from typing import Annotated

_log = logging.getLogger("uvicorn.error")

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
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


async def _resolve_user_from_token_unverified(
    token: str, session: AsyncSession
) -> User | None:
    """Decode a JWT without verification and look up the user by sub.

    Used in dev mode (auth_enabled=False) so that real Auth0 sessions
    resolve to their actual DB user and role instead of the hardcoded dev user.
    Returns None if decoding fails or the user doesn't exist in the DB.
    """
    import json
    import base64

    try:
        # Decode JWT payload without signature verification
        parts = token.split(".")
        if len(parts) < 2:
            return None
        # Add padding for base64url
        payload_b64 = parts[1] + "=" * (4 - len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        sub = payload.get("sub")
        if not sub:
            return None
    except Exception:
        return None

    from sqlalchemy.orm import selectinload

    result = await session.execute(
        select(User)
        .options(selectinload(User.organization))
        .where(User.auth0_sub == sub)
    )
    return result.scalar_one_or_none()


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


async def resolve_role(
    session: AsyncSession,
    org_id: uuid.UUID,
    idp_groups: list[str],
    idp_direct_role: str | None,
) -> UserRole:
    """Resolve a user's role from IdP claims.

    Resolution order:
    1. Groups → direct match against UserRole enum (e.g. Auth0 role "admin" → ADMIN)
    2. Groups → DB role_mappings lookup (e.g. "AD_Managers" → PM)
    3. Direct role claim fallback
    4. VIEWER default
    """
    if idp_groups:
        # Step 1: Try matching group names directly as role values
        # (handles Auth0 roles named "admin", "pm", "caretaker", etc.)
        direct_matches = []
        for group in idp_groups:
            try:
                role = UserRole(group.lower())
                direct_matches.append(role)
            except ValueError:
                pass
        if direct_matches:
            # Least-privilege: pick the most restrictive role when multiple match.
            # Prevents accidental escalation when a user has multiple Auth0 roles.
            return max(direct_matches, key=lambda r: _ROLE_LEVEL.get(r, 99))

        # Step 2: Check DB role_mappings for custom group→role mappings
        result = await session.execute(
            select(RoleMapping).where(
                RoleMapping.org_id == org_id,
                RoleMapping.external_group.in_(idp_groups),
            )
        )
        mappings = result.scalars().all()
        if mappings:
            # Least-privilege: pick the most restrictive mapped role
            best = max(mappings, key=lambda m: _ROLE_LEVEL.get(m.role, 99))
            return best.role

    # Step 3: Fallback to direct role claim
    if idp_direct_role:
        try:
            return UserRole(idp_direct_role.lower())
        except ValueError:
            pass  # Invalid role string — fall through to VIEWER

    return UserRole.VIEWER


# Backward-compat alias
_resolve_role = resolve_role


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
        # If a Bearer token is provided, try to resolve the real user from it
        # so dev mode respects actual Auth0 identities and roles.
        if credentials is not None:
            user = await _resolve_user_from_token_unverified(
                credentials.credentials, session
            )
            if user is not None:
                return user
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

    # Build claim namespace (configurable, or derived from auth0_domain)
    _ns = settings.auth0_claim_namespace
    if not _ns:
        _ns = f"https://{settings.auth0_domain}/" if settings.auth0_domain else ""

    # Extract profile claims — prefer standard OIDC, then namespaced
    email = payload.get("email") or (_ns and payload.get(f"{_ns}email"))
    name = payload.get("name") or (_ns and payload.get(f"{_ns}name")) or payload.get("nickname")
    idp_groups: list[str] = (_ns and payload.get(f"{_ns}groups", [])) or []
    idp_direct_role_str: str | None = _ns and payload.get(f"{_ns}role")

    # Fallback: call Auth0 /userinfo when email is missing from JWT
    if not email:
        try:
            from src.core.security import fetch_userinfo

            userinfo = await fetch_userinfo(credentials.credentials)
            email = userinfo.get("email")
            name = name or userinfo.get("name") or userinfo.get("nickname")
        except Exception:
            pass

    # Fallback: fetch roles from Auth0 Management API when JWT has no group claims
    if not idp_groups and settings.auth0_client_secret:
        try:
            from src.core.security import fetch_user_roles

            idp_groups = await fetch_user_roles(auth0_sub)
        except Exception as exc:
            _log.warning("[AUTH] M2M role fetch failed for %s: %s", auth0_sub, exc)

    email = email or f"{auth0_sub}@unknown"
    name = name or email

    # Look up existing user (eager-load organization to avoid lazy-load in async)
    from sqlalchemy.orm import selectinload

    result = await session.execute(
        select(User)
        .options(selectinload(User.organization))
        .where(User.auth0_sub == auth0_sub)
    )
    user = result.scalar_one_or_none()

    if user is None:
        # Auto-provision on first login (email/name already extracted above)

        # Determine org: Auth0 org claim → email domain match → default
        org = None
        auth0_org_id = payload.get("org_id")
        if auth0_org_id:
            result = await session.execute(
                select(Organization).where(
                    Organization.auth0_org_id == auth0_org_id
                )
            )
            org = result.scalar_one_or_none()

        if org is None and "@" in email:
            # Try matching by email domain
            domain = email.split("@")[1].lower()
            result = await session.execute(
                select(Organization).where(
                    func.lower(Organization.domain) == domain
                )
            )
            org = result.scalar_one_or_none()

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

        resolved_role = await resolve_role(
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
        # Sync profile info on every login (email/name already extracted above)
        if email and not email.endswith("@unknown") and user.email != email:
            user.email = email
        if name and name != user.name and not name.endswith("@unknown"):
            user.name = name

        # Sync role from IdP on every request (IdP is source of truth)
        if idp_groups or idp_direct_role_str:
            resolved_role = await resolve_role(
                session, user.org_id, idp_groups, idp_direct_role_str
            )
            if user.role != resolved_role:
                _log.info("[AUTH] Role updated: %s %s → %s", user.email, user.role.value, resolved_role.value)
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
