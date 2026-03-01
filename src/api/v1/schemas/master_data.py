"""Master data Pydantic schemas."""

from pydantic import BaseModel, Field


class UnitMasterRecord(BaseModel):
    """A single unit master data record."""

    id: str
    building_erp_id: str
    unit_id: str
    street_address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    full_address: str | None = None
    tenant_id: str | None = None
    tenant_name: str | None = None
    tenant_email: str | None = None
    tenant_phone: str | None = None
    floor_level: str | None = None
    position: str | None = None
    portfolio_id: str | None = None
    unit_area_sqm: float | None = None


class UnitMasterListResponse(BaseModel):
    """Paginated list of unit master records."""

    items: list[UnitMasterRecord]
    total: int
    page: int
    page_size: int


class BuildingErpAliasRecord(BaseModel):
    """A single building ERP alias."""

    id: str
    building_id: str
    erp_id: str
    erp_system: str | None = None
    created_at: str | None = None


class PortfolioBuildingRecord(BaseModel):
    """A building with its master data summary."""

    building_id: str
    erp_id: str
    address: str
    unit_count: int = 0
    units_with_tenant: int = 0
    has_master_data: bool = False
    erp_aliases: list[BuildingErpAliasRecord] = Field(default_factory=list)


class PortfolioListResponse(BaseModel):
    """Paginated list of portfolio buildings with master data coverage."""

    items: list[PortfolioBuildingRecord]
    total: int
    page: int
    page_size: int


class MasterDataUploadResponse(BaseModel):
    """Response from master data CSV upload."""

    success: bool
    total_rows: int
    created: int
    updated: int
    errors: list[str] = Field(default_factory=list)
    buildings_created: int = 0
    buildings_enriched: int


# --- Alias Management ---


class CreateAliasRequest(BaseModel):
    """Request to add an ERP alias to a building."""

    building_id: str
    erp_id: str
    erp_system: str | None = None


class AliasListResponse(BaseModel):
    """List of aliases for a building."""

    aliases: list[BuildingErpAliasRecord]


# --- Building Merge ---


class MergeBuildingsRequest(BaseModel):
    """Request to merge two buildings (move all data to canonical)."""

    canonical_building_id: str
    duplicate_building_id: str


class MergeBuildingsResponse(BaseModel):
    """Result of a building merge operation."""

    success: bool
    tickets_moved: int
    aliases_moved: int
    units_moved: int


# --- Portfolio Sync ---


class SyncPortfolioResponse(BaseModel):
    """Result of syncing buildings to master data."""

    success: bool
    buildings_synced: int
    units_created: int


# --- Schema Handshake (column mapping for unknown ERPs) ---


class MasterDataFuzzyMatchItem(BaseModel):
    """A single fuzzy match result for master data column mapping."""

    source_column: str
    canonical_field: str
    confidence: int
    matched_reference: str


class MasterDataAnalyzeResponse(BaseModel):
    """Response from master data column analysis."""

    headers: list[str]
    auto_mapped: list[MasterDataFuzzyMatchItem]
    needs_confirmation: list[MasterDataFuzzyMatchItem]
    unmatched: list[str]


class MasterDataMappingEntry(BaseModel):
    """A single column mapping entry."""

    source_column: str
    canonical_field: str


class MasterDataConfirmRequest(BaseModel):
    """Request to save confirmed master data column mappings."""

    erp_system_hint: str | None = None
    mappings: list[MasterDataMappingEntry]
