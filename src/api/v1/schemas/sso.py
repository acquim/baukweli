"""SSO wizard request/response schemas."""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, field_validator


class IdpType(str, Enum):
    OKTA = "okta"
    GOOGLE_WORKSPACE = "google_workspace"
    AZURE_AD = "azure_ad"
    SAML_GENERIC = "saml_generic"


# ---------------------------------------------------------------------------
# Domain
# ---------------------------------------------------------------------------

_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?(\.[a-zA-Z]{2,})+$")


class DomainCheckRequest(BaseModel):
    domain: str

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        v = v.strip().lower()
        if not _DOMAIN_RE.match(v):
            raise ValueError("Invalid domain format")
        return v


class DomainCheckResponse(BaseModel):
    available: bool
    current_org_domain: str | None = None
    message: str


class DomainClaimRequest(BaseModel):
    domain: str

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        v = v.strip().lower()
        if not _DOMAIN_RE.match(v):
            raise ValueError("Invalid domain format")
        return v


class DomainClaimResponse(BaseModel):
    available: bool
    auth0_org_id: str | None = None
    wizard_step: str | None = None
    message: str


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------

class ConnectionConfigRequest(BaseModel):
    idp_type: IdpType

    # Okta
    okta_domain: str | None = None
    client_id: str | None = None
    client_secret: str | None = None

    # Google Workspace
    google_hd: str | None = None

    # Azure AD
    metadata_url: str | None = None

    # SAML Generic
    sign_in_url: str | None = None
    signing_cert: str | None = None


class ConnectionConfigResponse(BaseModel):
    connection_id: str
    idp_type: str
    status: str
    wizard_step: str


# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------

class TestConnectionResponse(BaseModel):
    status: str  # success | failed | not_available
    message: str
    tested_at: str | None = None


# ---------------------------------------------------------------------------
# Activate
# ---------------------------------------------------------------------------

class SsoActivateResponse(BaseModel):
    wizard_step: str
    message: str


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------

class SsoWizardStatusResponse(BaseModel):
    wizard_step: str | None = None
    idp_type: str | None = None
    connection_id: str | None = None
    domain_verified: bool = False
    configured_at: str | None = None
    tested_at: str | None = None
    test_result: str | None = None
    domain: str | None = None
    auth0_org_id: str | None = None
    sso_enabled: bool = False


# ---------------------------------------------------------------------------
# Reset
# ---------------------------------------------------------------------------

class SsoResetResponse(BaseModel):
    message: str
    wizard_step: str | None = None
