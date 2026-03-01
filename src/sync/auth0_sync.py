"""Auth0 → database user sync service.

Pulls users, roles, and org memberships from Auth0 Management API
and upserts them into the local database.  In production this runs
as a periodic cronjob; in dev it's invoked via ``python -m src.sync``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.config import get_settings
from src.core.auth import resolve_role
from src.core.security import get_m2m_token
from src.models.organization import Organization
from src.models.user import User

_log = logging.getLogger("auth0_sync")

# Prefixes for users managed outside Auth0 (never deactivated by sync)
_PROTECTED_SUB_PREFIXES = ("dev|", "scim|")


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class Auth0User:
    """Lightweight representation of an Auth0 user."""

    user_id: str
    email: str
    name: str
    roles: list[str] = field(default_factory=list)
    org_ids: list[str] = field(default_factory=list)


@dataclass
class OrgStats:
    """Per-organization sync counters."""

    created: int = 0
    updated: int = 0
    deactivated: int = 0
    reactivated: int = 0


@dataclass
class SyncResult:
    """Counters returned after a sync run."""

    created: int = 0
    updated: int = 0
    deactivated: int = 0
    reactivated: int = 0
    skipped: int = 0
    errors: int = 0
    by_org: dict[str, OrgStats] = field(default_factory=dict)

    def _org(self, slug: str) -> OrgStats:
        if slug not in self.by_org:
            self.by_org[slug] = OrgStats()
        return self.by_org[slug]


# ---------------------------------------------------------------------------
# Auth0 client protocol + real implementation
# ---------------------------------------------------------------------------


@runtime_checkable
class Auth0ClientProtocol(Protocol):
    """Protocol for Auth0 Management API access (mockable in tests)."""

    async def list_users(self) -> list[Auth0User]: ...
    async def get_user_roles(self, user_id: str) -> list[str]: ...
    async def get_org_member_roles(self, org_id: str, user_id: str) -> list[str]: ...
    async def list_organizations(self) -> list[dict]: ...
    async def list_org_members(self, org_id: str) -> list[str]: ...


class Auth0Client:
    """Real httpx-based Auth0 Management API client."""

    def __init__(self, domain: str, token: str) -> None:
        self._base = f"https://{domain}/api/v2"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def list_users(self) -> list[Auth0User]:
        """Fetch all users (paginated, 100 per page)."""
        users: list[Auth0User] = []
        page = 0
        async with httpx.AsyncClient() as client:
            while True:
                resp = await client.get(
                    f"{self._base}/users",
                    headers=self._headers,
                    params={"per_page": 100, "page": page, "include_totals": "true"},
                )
                resp.raise_for_status()
                data = resp.json()
                for u in data.get("users", []):
                    users.append(
                        Auth0User(
                            user_id=u["user_id"],
                            email=u.get("email", ""),
                            name=u.get("name", u.get("email", "")),
                        )
                    )
                total = data.get("total", 0)
                if (page + 1) * 100 >= total:
                    break
                page += 1
        return users

    async def get_user_roles(self, user_id: str) -> list[str]:
        """Fetch user-level roles for a single user."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._base}/users/{user_id}/roles",
                headers=self._headers,
            )
            if resp.status_code != 200:
                return []
            return [r["name"].lower() for r in resp.json() if "name" in r]

    async def get_org_member_roles(self, org_id: str, user_id: str) -> list[str]:
        """Fetch organization-level roles for a member."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._base}/organizations/{org_id}/members/{user_id}/roles",
                headers=self._headers,
            )
            if resp.status_code != 200:
                return []
            return [r["name"].lower() for r in resp.json() if "name" in r]

    async def list_organizations(self) -> list[dict]:
        """Fetch all Auth0 organizations (paginated)."""
        orgs: list[dict] = []
        page = 0
        async with httpx.AsyncClient() as client:
            while True:
                resp = await client.get(
                    f"{self._base}/organizations",
                    headers=self._headers,
                    params={"per_page": 100, "page": page, "include_totals": "true"},
                )
                resp.raise_for_status()
                data = resp.json()
                orgs.extend(data.get("organizations", []))
                total = data.get("total", 0)
                if (page + 1) * 100 >= total:
                    break
                page += 1
        return orgs

    async def list_org_members(self, org_id: str) -> list[str]:
        """Fetch member user_ids for an Auth0 organization."""
        members: list[str] = []
        page = 0
        async with httpx.AsyncClient() as client:
            while True:
                resp = await client.get(
                    f"{self._base}/organizations/{org_id}/members",
                    headers=self._headers,
                    params={"per_page": 100, "page": page, "include_totals": "true"},
                )
                resp.raise_for_status()
                data = resp.json()
                for m in data.get("members", []):
                    members.append(m["user_id"])
                total = data.get("total", 0)
                if (page + 1) * 100 >= total:
                    break
                page += 1
        return members


# ---------------------------------------------------------------------------
# Syncer orchestrator
# ---------------------------------------------------------------------------


class Auth0Syncer:
    """Orchestrates the Auth0 → DB user sync."""

    def __init__(
        self,
        client: Auth0ClientProtocol,
        session: AsyncSession,
        dry_run: bool = False,
        target_org: Organization | None = None,
    ) -> None:
        self._client = client
        self._session = session
        self._dry_run = dry_run
        self._target_org = target_org

    async def sync(self) -> SyncResult:
        result = SyncResult()

        # When scoped to a single org with an auth0_org_id, only fetch
        # that org's members instead of all Auth0 users.
        if self._target_org and self._target_org.auth0_org_id:
            return await self._sync_single_org(result)

        return await self._sync_all(result)

    async def _sync_single_org(self, result: SyncResult) -> SyncResult:
        """Sync only members of a single Auth0 organization."""
        org = self._target_org
        assert org is not None and org.auth0_org_id is not None

        # 1. Fetch members of this org from Auth0
        member_ids = await self._client.list_org_members(org.auth0_org_id)
        _log.info("Fetched %d members for org %s from Auth0", len(member_ids), org.name)

        # 2. Fetch user details for each member
        all_auth0_users = await self._client.list_users()
        users_by_id = {u.user_id: u for u in all_auth0_users}

        auth0_members: list[Auth0User] = []
        for uid in member_ids:
            au = users_by_id.get(uid)
            if au:
                # Fetch org-level roles for this member
                org_roles = await self._client.get_org_member_roles(org.auth0_org_id, uid)
                user_roles = await self._client.get_user_roles(uid)
                au.roles = list(dict.fromkeys(user_roles + org_roles))
                au.org_ids = [org.auth0_org_id]
                auth0_members.append(au)

        # 3. Load existing DB users for this org
        users_result = await self._session.execute(
            select(User).where(User.org_id == org.id)
        )
        db_users_by_sub: dict[str, User] = {
            u.auth0_sub: u for u in users_result.scalars().all()
        }

        seen_subs: set[str] = set()

        # 4. Upsert each member
        for au in auth0_members:
            seen_subs.add(au.user_id)
            existing = db_users_by_sub.get(au.user_id)

            role = await resolve_role(
                self._session,
                org.id,
                au.roles,
                au.roles[0] if au.roles else None,
            )

            if existing is None:
                # Check if user exists in another org (cross-org user)
                cross_result = await self._session.execute(
                    select(User).where(User.auth0_sub == au.user_id)
                )
                cross_user = cross_result.scalar_one_or_none()
                if cross_user:
                    # User exists in another org — skip to avoid duplication
                    _log.debug(
                        "SKIP user %s (%s): already exists in another org",
                        au.user_id, au.email,
                    )
                    result.skipped += 1
                    continue

                if not self._dry_run:
                    user = User(
                        auth0_sub=au.user_id,
                        email=au.email,
                        name=au.name,
                        role=role,
                        org_id=org.id,
                        is_active=True,
                    )
                    self._session.add(user)
                result.created += 1
                result._org(org.name).created += 1
                _log.debug("CREATE user %s (%s) role=%s org=%s", au.user_id, au.email, role.value, org.name)
            else:
                changed = False
                if existing.email != au.email and au.email:
                    if not self._dry_run:
                        existing.email = au.email
                    changed = True
                if existing.name != au.name and au.name:
                    if not self._dry_run:
                        existing.name = au.name
                    changed = True
                if existing.role != role:
                    if not self._dry_run:
                        existing.role = role
                    changed = True
                if not existing.is_active:
                    if not self._dry_run:
                        existing.is_active = True
                    result.reactivated += 1
                    result._org(org.name).reactivated += 1
                    changed = True

                if changed:
                    result.updated += 1
                    result._org(org.name).updated += 1

        # 5. Deactivate org users not in Auth0 org members
        for sub, user in db_users_by_sub.items():
            if sub in seen_subs:
                continue
            if any(sub.startswith(p) for p in _PROTECTED_SUB_PREFIXES):
                continue
            if user.is_active:
                if not self._dry_run:
                    user.is_active = False
                result.deactivated += 1
                result._org(org.name).deactivated += 1
                _log.debug("DEACTIVATE user %s (%s)", sub, user.email)

        if not self._dry_run:
            await self._session.flush()

        return result

    async def _sync_all(self, result: SyncResult) -> SyncResult:
        """Sync all Auth0 users across all organizations."""
        # 1. Fetch all Auth0 users
        auth0_users = await self._client.list_users()
        _log.info("Fetched %d users from Auth0", len(auth0_users))

        # 2. Build org membership map: {user_id: [auth0_org_id, ...]}
        org_membership: dict[str, list[str]] = {}
        auth0_orgs = await self._client.list_organizations()
        for org in auth0_orgs:
            org_id = org["id"]
            members = await self._client.list_org_members(org_id)
            for uid in members:
                org_membership.setdefault(uid, []).append(org_id)

        # 3. Fetch roles for each user (user-level + org-level)
        for au in auth0_users:
            user_roles = await self._client.get_user_roles(au.user_id)
            au.org_ids = org_membership.get(au.user_id, [])

            # Also fetch org-level roles (Auth0 orgs assign roles per-member)
            org_roles: list[str] = []
            for auth0_oid in au.org_ids:
                org_roles.extend(
                    await self._client.get_org_member_roles(auth0_oid, au.user_id)
                )

            # Merge and deduplicate
            au.roles = list(dict.fromkeys(user_roles + org_roles))

        # 4. Load org lookup tables from DB
        orgs_result = await self._session.execute(select(Organization))
        db_orgs = orgs_result.scalars().all()

        org_by_auth0_id: dict[str, Organization] = {}
        org_by_domain: dict[str, Organization] = {}
        org_by_id: dict[str, Organization] = {}
        default_org: Organization | None = None
        for o in db_orgs:
            org_by_id[str(o.id)] = o
            if o.auth0_org_id:
                org_by_auth0_id[o.auth0_org_id] = o
            if o.domain:
                org_by_domain[o.domain.lower()] = o
            if o.slug == "default":
                default_org = o

        # 5. Load existing DB users keyed by auth0_sub
        users_result = await self._session.execute(select(User))
        db_users_by_sub: dict[str, User] = {
            u.auth0_sub: u for u in users_result.scalars().all()
        }

        # Track which subs we saw from Auth0
        seen_subs: set[str] = set()

        # 6. Upsert each Auth0 user
        for au in auth0_users:
            seen_subs.add(au.user_id)
            existing = db_users_by_sub.get(au.user_id)

            # Resolve org for this user
            org = self._resolve_org(au, org_by_auth0_id, org_by_domain, default_org)
            if org is None:
                _log.warning(
                    "Skipping user %s (%s): no org could be determined",
                    au.user_id,
                    au.email,
                )
                result.skipped += 1
                continue

            # Resolve role
            role = await resolve_role(
                self._session,
                org.id,
                au.roles,
                au.roles[0] if au.roles else None,
            )

            if existing is None:
                # Create new user
                if not self._dry_run:
                    user = User(
                        auth0_sub=au.user_id,
                        email=au.email,
                        name=au.name,
                        role=role,
                        org_id=org.id,
                        is_active=True,
                    )
                    self._session.add(user)
                result.created += 1
                result._org(org.name).created += 1
                _log.debug("CREATE user %s (%s) role=%s org=%s", au.user_id, au.email, role.value, org.name)
            else:
                # Update existing user
                changed = False
                if existing.email != au.email and au.email:
                    if not self._dry_run:
                        existing.email = au.email
                    changed = True
                if existing.name != au.name and au.name:
                    if not self._dry_run:
                        existing.name = au.name
                    changed = True
                if existing.role != role:
                    if not self._dry_run:
                        existing.role = role
                    changed = True

                # Reactivate if was deactivated
                if not existing.is_active:
                    if not self._dry_run:
                        existing.is_active = True
                    result.reactivated += 1
                    result._org(org.name).reactivated += 1
                    changed = True
                    _log.debug("REACTIVATE user %s (%s)", au.user_id, au.email)

                if changed:
                    result.updated += 1
                    result._org(org.name).updated += 1
                    _log.debug("UPDATE user %s (%s)", au.user_id, au.email)

        # 7. Deactivate DB users not found in Auth0
        for sub, user in db_users_by_sub.items():
            if sub in seen_subs:
                continue
            # Skip protected prefixes
            if any(sub.startswith(p) for p in _PROTECTED_SUB_PREFIXES):
                continue
            if user.is_active:
                if not self._dry_run:
                    user.is_active = False
                result.deactivated += 1
                org_obj = org_by_id.get(str(user.org_id))
                result._org(org_obj.name if org_obj else "unknown").deactivated += 1
                _log.debug("DEACTIVATE user %s (%s)", sub, user.email)

        # 8. Flush changes
        if not self._dry_run:
            await self._session.flush()

        return result

    @staticmethod
    def _resolve_org(
        au: Auth0User,
        org_by_auth0_id: dict[str, Organization],
        org_by_domain: dict[str, Organization],
        default_org: Organization | None,
    ) -> Organization | None:
        """Resolve org: Auth0 membership → email domain → default."""
        # Try Auth0 org membership first
        for auth0_org_id in au.org_ids:
            org = org_by_auth0_id.get(auth0_org_id)
            if org:
                return org

        # Try email domain match
        if "@" in au.email:
            domain = au.email.split("@")[1].lower()
            org = org_by_domain.get(domain)
            if org:
                return org

        return default_org


# ---------------------------------------------------------------------------
# Top-level entry
# ---------------------------------------------------------------------------


async def run_sync(dry_run: bool = False) -> SyncResult:
    """Top-level entry: get M2M token, create client, open session, run syncer."""
    settings = get_settings()

    if not settings.auth0_domain or not settings.auth0_client_secret:
        _log.error("Auth0 domain and client_secret must be configured")
        return SyncResult(errors=1)

    token = await get_m2m_token()
    if not token:
        _log.error("Failed to obtain Auth0 M2M token")
        return SyncResult(errors=1)

    auth0_client = Auth0Client(domain=settings.auth0_domain, token=token)

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        syncer = Auth0Syncer(client=auth0_client, session=session, dry_run=dry_run)
        result = await syncer.sync()
        if not dry_run:
            await session.commit()

    await engine.dispose()
    return result


async def user_sync_loop() -> None:
    """Periodically sync Auth0 users into the local database.

    Follows the same pattern as sentinel_loop / sla_check_loop / digest_loop.
    """
    import asyncio

    settings = get_settings()
    interval = settings.user_sync_interval_hours * 3600
    if interval <= 0:
        return

    _log.info("User sync loop started (interval: %dh)", settings.user_sync_interval_hours)

    while True:
        await asyncio.sleep(interval)
        try:
            result = await run_sync()
            _log.info(
                "User sync completed: created=%d updated=%d deactivated=%d reactivated=%d skipped=%d errors=%d",
                result.created,
                result.updated,
                result.deactivated,
                result.reactivated,
                result.skipped,
                result.errors,
            )
        except Exception:
            _log.exception("User sync loop iteration failed")
