"""SSO configuration service layer.

Provides a protocol-based abstraction for SSO provider operations.
LocalSsoProvider stores config in Organization.settings JSONB (no external calls).
Swap for a real Auth0ManagementProvider when Auth0 M2M credentials are available.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Protocol, runtime_checkable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from src.models.organization import Organization


# ---------------------------------------------------------------------------
# Provider protocol
# ---------------------------------------------------------------------------

@runtime_checkable
class SsoProviderProtocol(Protocol):
    """Interface for SSO provider backends."""

    async def create_organization(self, org_name: str, domain: str) -> str:
        """Create an IdP organization and return its external ID."""
        ...

    async def create_connection(
        self, org_external_id: str, idp_type: str, config: dict
    ) -> str:
        """Create an IdP connection and return a connection ID."""
        ...

    async def test_connection(self, connection_id: str) -> dict:
        """Test a configured connection. Returns {status, message}."""
        ...

    async def delete_connection(self, connection_id: str) -> None:
        """Remove a connection from the IdP."""
        ...


# ---------------------------------------------------------------------------
# Local stub provider (stores everything in JSONB, no real IdP calls)
# ---------------------------------------------------------------------------

class LocalSsoProvider:
    """No-op stub that records config in Organization.settings["sso"]."""

    async def create_organization(self, org_name: str, domain: str) -> str:
        return f"org_local_{uuid.uuid4().hex[:12]}"

    async def create_connection(
        self, org_external_id: str, idp_type: str, config: dict
    ) -> str:
        return f"con_local_{uuid.uuid4().hex[:12]}"

    async def test_connection(self, connection_id: str) -> dict:
        return {"status": "success", "message": "Local stub: connection OK"}

    async def delete_connection(self, connection_id: str) -> None:
        pass


# ---------------------------------------------------------------------------
# SSO Service (orchestrator)
# ---------------------------------------------------------------------------

class SsoService:
    """Orchestrates SSO wizard operations against org settings JSONB."""

    def __init__(self, provider: SsoProviderProtocol) -> None:
        self._provider = provider

    # -- helpers --

    @staticmethod
    def _sso(org: Organization) -> dict:
        """Return the sso sub-dict from settings, creating if absent."""
        if org.settings is None:
            org.settings = {}
        return org.settings.setdefault("sso", {})

    # -- domain --

    async def check_domain(
        self, session: AsyncSession, domain: str, org_id: uuid.UUID
    ) -> dict:
        """Check whether *domain* is available (not claimed by another org)."""
        result = await session.execute(
            select(Organization).where(
                func.lower(Organization.domain) == domain.lower(),
                Organization.id != org_id,
            )
        )
        taken_by = result.scalar_one_or_none()
        if taken_by:
            return {"available": False, "message": "Domain is already claimed by another organization"}
        return {"available": True, "message": "Domain is available"}

    async def claim_domain(
        self, session: AsyncSession, org: Organization, domain: str
    ) -> dict:
        """Claim a domain: set org.domain, create Auth0 org, advance wizard."""
        # Check availability first
        check = await self.check_domain(session, domain, org.id)
        if not check["available"]:
            return {**check, "wizard_step": self._sso(org).get("wizard_step")}

        org.domain = domain
        auth0_org_id = await self._provider.create_organization(org.name, domain)
        org.auth0_org_id = auth0_org_id

        sso = self._sso(org)
        sso["wizard_step"] = "domain_claimed"
        sso["domain_verified"] = False
        flag_modified(org, "settings")

        return {
            "available": True,
            "auth0_org_id": auth0_org_id,
            "wizard_step": "domain_claimed",
            "message": "Domain claimed successfully",
        }

    # -- connection --

    async def configure_connection(
        self, org: Organization, idp_type: str, config: dict
    ) -> dict:
        """Store IdP connection config and advance wizard."""
        sso = self._sso(org)
        connection_id = await self._provider.create_connection(
            org.auth0_org_id or "", idp_type, config
        )
        sso["idp_type"] = idp_type
        sso["connection_id"] = connection_id
        sso["wizard_step"] = "connection_configured"
        sso["configured_at"] = datetime.now(timezone.utc).isoformat()
        flag_modified(org, "settings")
        return {
            "connection_id": connection_id,
            "idp_type": idp_type,
            "status": "configured",
            "wizard_step": "connection_configured",
        }

    # -- test --

    async def test_connection(self, org: Organization) -> dict:
        """Test the current connection and record the result."""
        sso = self._sso(org)
        connection_id = sso.get("connection_id")
        if not connection_id:
            return {
                "status": "not_available",
                "message": "No connection configured yet",
                "tested_at": None,
            }

        result = await self._provider.test_connection(connection_id)
        now = datetime.now(timezone.utc).isoformat()
        sso["tested_at"] = now
        sso["test_result"] = result["status"]
        if result["status"] == "success":
            sso["wizard_step"] = "tested"
        flag_modified(org, "settings")
        return {
            "status": result["status"],
            "message": result["message"],
            "tested_at": now,
        }

    # -- activate --

    async def activate(self, org: Organization) -> dict:
        """Mark the SSO setup as active and set tenant_status to active."""
        sso = self._sso(org)
        sso["wizard_step"] = "active"
        flag_modified(org, "settings")
        org.tenant_status = "active"
        return {"wizard_step": "active", "message": "SSO activated"}

    # -- reset --

    async def reset(self, org: Organization) -> dict:
        """Clear SSO config and auth0_org_id so the wizard can restart."""
        sso = self._sso(org)
        connection_id = sso.get("connection_id")
        if connection_id:
            await self._provider.delete_connection(connection_id)

        org.auth0_org_id = None
        if org.settings and "sso" in org.settings:
            del org.settings["sso"]
            flag_modified(org, "settings")
        return {"message": "SSO configuration reset", "wizard_step": None}

    # -- status --

    def get_status(self, org: Organization) -> dict:
        """Return the current SSO wizard state."""
        sso = self._sso(org) if org.settings and "sso" in org.settings else {}
        return {
            "wizard_step": sso.get("wizard_step"),
            "idp_type": sso.get("idp_type"),
            "connection_id": sso.get("connection_id"),
            "domain_verified": sso.get("domain_verified", False),
            "configured_at": sso.get("configured_at"),
            "tested_at": sso.get("tested_at"),
            "test_result": sso.get("test_result"),
            "domain": org.domain,
            "auth0_org_id": org.auth0_org_id,
            "sso_enabled": org.auth0_org_id is not None,
        }


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_sso_service() -> SsoService:
    """Create an SsoService with the appropriate provider.

    Uses LocalSsoProvider always for now.  When Auth0 Management API
    integration is added, this will check for `auth0_client_secret`
    and swap in the real provider.
    """
    return SsoService(provider=LocalSsoProvider())
