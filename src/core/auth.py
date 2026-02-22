"""FastAPI authentication dependencies."""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

_log = logging.getLogger("uvicorn.error")

from fastapi import Depends, HTTPException, Query, status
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
    from sqlalchemy.orm import selectinload

    result = await session.execute(
        select(User)
        .options(selectinload(User.organization))
        .where(User.id == _DEV_USER_ID)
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


async def _get_current_user_core(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_async_session),
) -> User:
    """Core user resolution logic (JWT decode, lookup/provision, role sync).

    Returns the User without any tenant status check.
    """
    settings = get_settings()

    # Dev mode bypass — no token at all → hardcoded dev user
    if not settings.auth_enabled and credentials is None:
        return await _get_or_create_dev_user(session)

    # Auth required (when auth is enabled)
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Decode JWT — skip signature verification when auth is disabled (dev mode)
    if settings.auth_enabled:
        try:
            from src.core.security import verify_token

            payload = verify_token(credentials.credentials)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
    else:
        import json as _json
        import base64 as _b64

        try:
            parts = credentials.credentials.split(".")
            payload_b64 = parts[1] + "=" * (4 - len(parts[1]) % 4)
            payload = _json.loads(_b64.urlsafe_b64decode(payload_b64))
        except Exception:
            return await _get_or_create_dev_user(session)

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

        org_just_created = False
        if org is None and "@" in email:
            # Auto-create org — derive name from email domain, link auth0 org_id
            domain = email.split("@")[1].lower()
            slug = domain.split(".")[0]  # e.g. "akilitech.com" → "akilitech"
            org_name = slug.replace("-", " ").title()

            # Ensure slug uniqueness
            result = await session.execute(
                select(Organization).where(Organization.slug == slug)
            )
            if result.scalar_one_or_none() is not None:
                slug = f"{slug}-{uuid.uuid4().hex[:6]}"

            org = Organization(
                name=org_name,
                slug=slug,
                domain=domain,
                auth0_org_id=auth0_org_id,
            )
            session.add(org)
            await session.flush()
            org_just_created = True
            _log.info("[AUTH] Auto-created org: %s (slug=%s, domain=%s, auth0_org_id=%s)", org.name, org.slug, org.domain, auth0_org_id)

        if org is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No organization available for user provisioning",
            )

        # First user in an org is ADMIN (org creator / initial setup)
        user_count = await session.scalar(
            select(func.count()).select_from(User).where(User.org_id == org.id)
        )
        if user_count == 0:
            resolved_role = UserRole.ADMIN
        else:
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


async def get_current_user(
    user: User = Depends(_get_current_user_core),
) -> User:
    """Resolve the current user and enforce tenant status.

    Raises HTTP 403 for users in non-active orgs (suspended/pending),
    unless they are platform users.
    """
    org = user.organization
    if org and not is_platform_user(user):
        tenant_status = getattr(org, "tenant_status", "active")
        if tenant_status and tenant_status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Organization is {tenant_status}",
            )
    return user


async def get_current_user_any_status(
    user: User = Depends(_get_current_user_core),
) -> User:
    """Resolve the current user without tenant status enforcement.

    Used only by endpoints that must remain accessible to suspended org
    users (e.g. /auth/me so they can discover their org status).
    """
    return user


async def get_current_org(
    user: User = Depends(get_current_user),
) -> Organization:
    """Get the organization for the current user."""
    return user.organization


# Type aliases for dependency injection
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserAnyStatus = Annotated[User, Depends(get_current_user_any_status)]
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


# --- Platform tenancy ---

def is_platform_user(user: User) -> bool:
    """Check if user belongs to the platform (super) organization."""
    return getattr(user.organization, "is_platform", False)


def require_tenant_user(user: User) -> None:
    """Raise 403 if user is a platform user trying to write tenant data."""
    if is_platform_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform users have read-only access to tenant data.",
        )


def _require_platform_admin(user: User = Depends(get_current_user)) -> User:
    """Dependency: requires ADMIN role in the platform organization."""
    if _ROLE_LEVEL[user.role] > _ROLE_LEVEL[UserRole.ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Required role: admin or higher.",
        )
    if not is_platform_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform admin access required.",
        )
    return user


PlatformAdminUser = Annotated[User, Depends(_require_platform_admin)]


@dataclass
class OrgScope:
    """Resolved org scope for data queries.

    For regular users: org_id is always their own, is_cross_org is False.
    For platform users: org_id is the requested scope (None = all orgs).
    """

    org_id: uuid.UUID | None
    is_cross_org: bool
    user: User

    def filter_for(self, model_class):
        """Return a list of SQLAlchemy WHERE clauses for org scoping.

        Usage: ``query.where(*scope.filter_for(Building))``
        Returns an empty list when platform user views all orgs (no filter).
        """
        if self.org_id is not None:
            return [model_class.org_id == self.org_id]
        if self.is_cross_org:
            return []  # Platform user — all orgs
        return [model_class.org_id == self.user.org_id]


async def resolve_org_scope(
    current_user: User = Depends(get_current_user),
    scope_org_id: uuid.UUID | None = Query(
        None, description="Filter by org (platform users only)"
    ),
) -> OrgScope:
    """Dependency: resolve the effective org scope for data queries.

    Platform users can pass ``scope_org_id`` to view a specific org's data.
    When omitted, scopes to the platform user's own org (not all orgs).
    Regular users always see their own org only.
    """
    if is_platform_user(current_user):
        return OrgScope(
            org_id=scope_org_id or current_user.org_id,
            is_cross_org=True,
            user=current_user,
        )
    return OrgScope(
        org_id=current_user.org_id, is_cross_org=False, user=current_user
    )


ScopedOrg = Annotated[OrgScope, Depends(resolve_org_scope)]
