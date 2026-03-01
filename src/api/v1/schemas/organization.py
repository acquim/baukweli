"""Organization schemas for admin settings."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class OrganizationResponse(BaseModel):
    """Organization details visible to admins."""

    id: UUID
    name: str
    slug: str
    domain: str | None
    auth0_org_id: str | None
    sso_enabled: bool
    tenant_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrganizationUpdateRequest(BaseModel):
    """Partial update for organization settings."""

    name: str | None = None
    domain: str | None = None


# --- Vendor Governance Settings ---

class VendorGovernanceSettings(BaseModel):
    """Vendor governance thresholds stored in org settings."""

    warning_ghost_rate: float = 25.0
    probation_ghost_rate: float = 40.0
    block_ghost_rate: float = 60.0
    min_tickets_for_action: int = 10
    high_liability_multiplier: float = 1.5


class VendorGovernanceUpdateRequest(BaseModel):
    """Partial update for vendor governance thresholds."""

    warning_ghost_rate: float | None = None
    probation_ghost_rate: float | None = None
    block_ghost_rate: float | None = None
    min_tickets_for_action: int | None = None
    high_liability_multiplier: float | None = None


# --- Webhook Settings ---


class WebhookConfig(BaseModel):
    url: str = ""
    secret: str = ""
    enabled: bool = False


class WebhookSettings(BaseModel):
    vendor_status_changed: WebhookConfig = WebhookConfig()
    sentinel_alerts: WebhookConfig = WebhookConfig()


class WebhookSettingsUpdate(BaseModel):
    vendor_status_changed: WebhookConfig | None = None
    sentinel_alerts: WebhookConfig | None = None


class WebhookTestRequest(BaseModel):
    event: str  # "vendor_status_changed" or "sentinel_alerts"


# --- User Sync ---


class UserSyncResponse(BaseModel):
    """Result counters from an Auth0 user sync run."""

    created: int
    updated: int
    deactivated: int
    reactivated: int
    skipped: int
    errors: int


class OrgUserItem(BaseModel):
    """A user belonging to the current organization."""

    id: str
    email: str
    name: str | None
    role: str
    is_active: bool
    last_login_at: str | None

    model_config = {"from_attributes": True}


class OrgUsersResponse(BaseModel):
    """List of users in an organization."""

    users: list[OrgUserItem]
