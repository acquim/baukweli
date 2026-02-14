"""SCIM 2.0 Pydantic schemas (RFC 7643/7644)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


# --- SCIM Error ---


class ScimError(BaseModel):
    """RFC 7644 Section 3.12 error response."""

    schemas: list[str] = ["urn:ietf:params:scim:api:messages:2.0:Error"]
    detail: str
    status: str  # HTTP status code as string per spec


# --- SCIM User Resource ---


class ScimName(BaseModel):
    """SCIM name sub-attribute."""

    formatted: str | None = None
    familyName: str | None = None
    givenName: str | None = None


class ScimEmail(BaseModel):
    """SCIM email sub-attribute."""

    value: str
    type: str = "work"
    primary: bool = True


class ScimMeta(BaseModel):
    """SCIM resource metadata."""

    resourceType: str = "User"
    created: datetime | None = None
    lastModified: datetime | None = None
    location: str | None = None


class ScimUserResource(BaseModel):
    """SCIM User resource representation."""

    schemas: list[str] = ["urn:ietf:params:scim:schemas:core:2.0:User"]
    id: str
    externalId: str | None = None
    userName: str
    name: ScimName | None = None
    emails: list[ScimEmail] | None = None
    active: bool = True
    meta: ScimMeta | None = None


# --- SCIM List Response ---


class ScimListResponse(BaseModel):
    """RFC 7644 Section 3.4.2 list response."""

    schemas: list[str] = ["urn:ietf:params:scim:api:messages:2.0:ListResponse"]
    totalResults: int
    startIndex: int = 1
    itemsPerPage: int
    Resources: list[ScimUserResource] = Field(default_factory=list)


# --- SCIM Create/Update Requests ---


class ScimUserCreateRequest(BaseModel):
    """Body for POST /scim/v2/Users."""

    schemas: list[str] = ["urn:ietf:params:scim:schemas:core:2.0:User"]
    externalId: str | None = None
    userName: str
    name: ScimName | None = None
    emails: list[ScimEmail] | None = None
    active: bool = True


class ScimPatchOp(BaseModel):
    """Single SCIM PATCH operation."""

    op: str  # "replace", "add", "remove"
    path: str | None = None
    value: dict | str | bool | list | None = None


class ScimPatchRequest(BaseModel):
    """RFC 7644 Section 3.5.2 PATCH request."""

    schemas: list[str] = ["urn:ietf:params:scim:api:messages:2.0:PatchOp"]
    Operations: list[ScimPatchOp]


# --- Discovery Schemas ---


class ScimAuthenticationScheme(BaseModel):
    type: str
    name: str
    description: str


class ScimPatchConfig(BaseModel):
    supported: bool = True


class ScimBulkConfig(BaseModel):
    supported: bool = False
    maxOperations: int = 0
    maxPayloadSize: int = 0


class ScimFilterConfig(BaseModel):
    supported: bool = True
    maxResults: int = 100


class ScimChangePasswordConfig(BaseModel):
    supported: bool = False


class ScimSortConfig(BaseModel):
    supported: bool = False


class ScimETagConfig(BaseModel):
    supported: bool = False


class ScimServiceProviderConfig(BaseModel):
    """RFC 7643 Section 5 Service Provider Config."""

    schemas: list[str] = [
        "urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"
    ]
    patch: ScimPatchConfig = Field(default_factory=ScimPatchConfig)
    bulk: ScimBulkConfig = Field(default_factory=ScimBulkConfig)
    filter: ScimFilterConfig = Field(default_factory=ScimFilterConfig)
    changePassword: ScimChangePasswordConfig = Field(
        default_factory=ScimChangePasswordConfig
    )
    sort: ScimSortConfig = Field(default_factory=ScimSortConfig)
    etag: ScimETagConfig = Field(default_factory=ScimETagConfig)
    authenticationSchemes: list[ScimAuthenticationScheme] = Field(
        default_factory=lambda: [
            ScimAuthenticationScheme(
                type="oauthbearertoken",
                name="OAuth Bearer Token",
                description="Authentication using a bearer token",
            )
        ]
    )


# --- Admin Token Management ---


class ScimTokenCreateRequest(BaseModel):
    """Request to generate a new SCIM token."""

    description: str | None = None
    expires_in_days: int | None = None


class ScimTokenCreateResponse(BaseModel):
    """Response containing the plaintext token (shown only once)."""

    id: UUID
    token: str
    description: str | None
    expires_at: datetime | None
    created_at: datetime


class ScimTokenInfo(BaseModel):
    """Token info without the plaintext token."""

    id: UUID
    description: str | None
    is_active: bool
    expires_at: datetime | None
    created_at: datetime
    last_used_at: datetime | None


class ScimTokenListResponse(BaseModel):
    """List of SCIM tokens for an org."""

    tokens: list[ScimTokenInfo]
