"""Master data (Stammdaten) upload and management endpoints."""

import csv
import io
import logging
import uuid

import json

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.master_data import (
    AliasListResponse,
    BuildingErpAliasRecord,
    CreateAliasRequest,
    MasterDataAnalyzeResponse,
    MasterDataConfirmRequest,
    MasterDataFuzzyMatchItem,
    MasterDataUploadResponse,
    MergeBuildingsRequest,
    MergeBuildingsResponse,
    PortfolioBuildingRecord,
    PortfolioListResponse,
    SyncPortfolioResponse,
    UnitMasterListResponse,
    UnitMasterRecord,
)
from src.core.auth import AdminUser, require_tenant_user
from src.core.dependencies import DbSession
from src.models.building import Building
from src.models.building_assignment import BuildingAssignment
from src.models.building_erp_alias import BuildingErpAlias
from src.models.custom_column_mapping import CustomColumnMapping
from src.models.dispatch_task import DispatchTask
from src.models.ticket import Ticket
from src.models.unit_master import UnitMaster
from src.models.warranty_certificate import WarrantyCertificate
from src.services.csv_handler.fuzzy_matcher import fuzzy_match_columns
from src.services.csv_handler.schema_detector import detect_delimiter, detect_encoding
from src.utils.unit_parser import (
    normalize_floor_level,
    normalize_position,
    parse_unit_position,
    update_building_dimensions,
)

_log = logging.getLogger(__name__)

router = APIRouter(prefix="/master-data", tags=["master-data"])

# Expected columns in master data CSV
_EXPECTED_COLUMNS = {
    "unit_id",
    "building_erp_id",
    "street_address",
    "city",
    "zip_code",
    "tenant_id",
    "tenant_name",
    "tenant_email",
    "tenant_phone",
    "floor_level",
    "position",
    "portfolio_id",
    "unit_area_sqm",
}

# German ERP column names → canonical master data column names
_COLUMN_ALIASES: dict[str, str] = {
    "Einheit_ID": "unit_id",
    "Einheit": "unit_id",
    "Einheitnr": "unit_id",
    "Einheit-Nr": "unit_id",
    "Liegenschaft_Nr": "building_erp_id",
    "Liegenschaft": "building_erp_id",
    "Gebaude_Nr": "building_erp_id",
    "Objektnr": "building_erp_id",
    "Objekt-Nr": "building_erp_id",
    "Nutzer_Name": "tenant_name",
    "Mieter": "tenant_name",
    "Nutzer_Email": "tenant_email",
    "Strasse": "street_address",
    "Straße": "street_address",
    "PLZ": "zip_code",
    "Ort": "city",
    "Nutzer_ID": "tenant_id",
    "Mieter_ID": "tenant_id",
    "Nutzer_Telefon": "tenant_phone",
    "Telefon": "tenant_phone",
    "Etage": "floor_level",
    "Stockwerk": "floor_level",
    "Geschoss": "floor_level",
    # Aareon Wodis specific aliases
    "Einheit_Nr": "unit_id",
    "Verwaltungseinheit": "unit_id",
    "VE-Nr": "unit_id",
    "Nutzeinheit": "unit_id",
    "NE-Nr": "unit_id",
    "WE_Nr": "portfolio_id",
    "WE-Nr": "portfolio_id",
    "Wirtschaftseinheit": "portfolio_id",
    "Lage": "position",
    "Mieter_Email": "tenant_email",
    "Mieter_Name": "tenant_name",
    "Mieternummer": "tenant_id",
    "Mieter-Nr": "tenant_id",
    "Mieter_Telefon": "tenant_phone",
    # Haufe axera specific aliases
    "ME_Nummer": "unit_id",
    "Liegenschaft_ID": "portfolio_id",
    "Gebaude_ID": "building_erp_id",
    "Kontakt_Tel": "tenant_phone",
    "Kontakt_Email": "tenant_email",
    "Flaeche": "unit_area_sqm",
    # Casavi specific aliases (English export)
    "Unit_ID": "unit_id",
    "Property_ID": "portfolio_id",
    "Building_Name": "building_erp_id",
    "Floor": "floor_level",
    "Position": "position",
    "Street": "street_address",
    "Zip": "zip_code",
    "City": "city",
    "Tenant_ID": "tenant_id",
    "Tenant_Name": "tenant_name",
    "Phone": "tenant_phone",
    "Email": "tenant_email",
    # Casavi specific aliases (German export)
    "Gebaeude_Name": "building_erp_id",
    "Externe_ID": "unit_id",
    # ix-Haus (CREM Solutions) specific aliases
    "WE": "portfolio_id",
    "Haus": "building_erp_id",
    "Fläche_m2": "unit_area_sqm",
}

def _build_master_data_corpus() -> dict[str, str]:
    """Build a reference corpus for master data fuzzy matching.

    Includes:
    - All _COLUMN_ALIASES keys → their canonical master data field
    - Canonical field names as identity mappings
    - Additional legacy sample headers
    """
    corpus: dict[str, str] = {}
    # Identity mappings for canonical field names
    for field_name in _EXPECTED_COLUMNS:
        corpus[field_name] = field_name
    # Also add house_number pseudo-field
    corpus["house_number"] = "house_number"
    # All alias keys
    for alias_key, canonical in _COLUMN_ALIASES.items():
        if alias_key not in corpus:
            corpus[alias_key] = canonical
    # Additional legacy sample headers
    _LEGACY_HEADERS = {
        "Objekt_Key": "building_erp_id",
        "Einheit_Code": "unit_id",
        "Flaeche_QM": "unit_area_sqm",
        "Nutzer_Anrede": "tenant_name",
        "HausNr": "house_number",
        "Status": "tenant_id",
    }
    for legacy_key, canonical in _LEGACY_HEADERS.items():
        if legacy_key not in corpus:
            corpus[legacy_key] = canonical
    return corpus


MASTER_DATA_CORPUS = _build_master_data_corpus()


# Columns where building_erp_id is scoped within a property (portfolio_id)
# and must be composed as "{portfolio_id}-{building_erp_id}" to be unique.
_COMPOSITE_BUILDING_COLUMNS = {"Gebaude_ID", "Building_Name", "Gebaeude_Name", "Haus"}

# Placeholder tenant values that should be treated as None
_VACANT_PLACEHOLDERS = {"VACANT", "N/A", "LEER", "LEERSTAND", "-", "--"}


def _clean_tenant_value(val: str | None) -> str | None:
    """Return None if the value is a vacancy/placeholder string."""
    if not val:
        return None
    stripped = val.strip()
    if not stripped or stripped.upper() in _VACANT_PLACEHOLDERS:
        return None
    return stripped


@router.post("/analyze", response_model=MasterDataAnalyzeResponse)
async def analyze_master_data_columns(
    session: DbSession,
    current_user: AdminUser,
    file: UploadFile = File(...),
) -> MasterDataAnalyzeResponse:
    """Analyze a master data CSV and return fuzzy column mapping suggestions."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    encoding = detect_encoding(content)
    try:
        text = content.decode(encoding)
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    lines = text.splitlines()
    if not lines:
        raise HTTPException(status_code=400, detail="Empty file")

    delimiter = detect_delimiter(lines[:10])

    reader = csv.reader(io.StringIO(lines[0]), delimiter=delimiter)
    headers = next(reader, [])
    if not headers:
        raise HTTPException(status_code=400, detail="No headers found")

    # Check for saved master_data mappings for this org — apply as exact matches
    saved_stmt = select(CustomColumnMapping).where(
        CustomColumnMapping.org_id == org_id,
        CustomColumnMapping.mapping_type == "master_data",
    )
    saved_result = await session.execute(saved_stmt)
    saved_mappings = {m.source_column: m.canonical_field for m in saved_result.scalars()}

    # Build effective corpus: saved mappings override fuzzy corpus
    corpus = dict(MASTER_DATA_CORPUS)
    for src_col, canonical in saved_mappings.items():
        corpus[src_col] = canonical

    result = fuzzy_match_columns(headers, reference_corpus=corpus)

    return MasterDataAnalyzeResponse(
        headers=headers,
        auto_mapped=[
            MasterDataFuzzyMatchItem(
                source_column=m.source_column,
                canonical_field=m.canonical_field,
                confidence=m.confidence,
                matched_reference=m.matched_reference,
            )
            for m in result.auto_mapped
        ],
        needs_confirmation=[
            MasterDataFuzzyMatchItem(
                source_column=m.source_column,
                canonical_field=m.canonical_field,
                confidence=m.confidence,
                matched_reference=m.matched_reference,
            )
            for m in result.needs_confirmation
        ],
        unmatched=result.unmatched,
    )


@router.post("/confirm-mapping")
async def confirm_master_data_mappings(
    session: DbSession,
    current_user: AdminUser,
    request: MasterDataConfirmRequest,
) -> dict:
    """Save confirmed column mappings for master data."""
    require_tenant_user(current_user)

    for entry in request.mappings:
        mapping = CustomColumnMapping(
            org_id=current_user.org_id,
            erp_system_hint=request.erp_system_hint,
            source_column=entry.source_column,
            canonical_field=entry.canonical_field,
            confidence=100,
            confirmed_by=current_user.id,
            mapping_type="master_data",
        )
        session.add(mapping)

    await session.flush()
    await session.commit()
    return {"saved": len(request.mappings)}


@router.post("/upload", response_model=MasterDataUploadResponse)
async def upload_master_data(
    session: DbSession,
    current_user: AdminUser,
    file: UploadFile = File(...),
    column_mapping: str | None = Form(None),
) -> MasterDataUploadResponse:
    """Upload a master data CSV (Stammdaten) to enrich buildings with real addresses."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    # Parse optional column_mapping JSON
    col_map: dict[str, str] = {}
    if column_mapping:
        try:
            col_map = json.loads(column_mapping)
        except (json.JSONDecodeError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid column_mapping JSON")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    # Detect encoding and decode
    encoding = detect_encoding(content)
    try:
        text = content.decode(encoding)
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    lines = text.splitlines()
    if not lines:
        raise HTTPException(status_code=400, detail="Empty file")

    delimiter = detect_delimiter(lines[:5])

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="Could not parse CSV headers")

    # Step 0: Apply user-provided column_mapping first (Schema Handshake)
    # Track whether house_number pseudo-field was mapped
    has_house_number_mapping = False
    house_number_source_col: str | None = None
    if col_map:
        user_remap: dict[str, str] = {}
        for src_col, canonical in col_map.items():
            if src_col in (reader.fieldnames or []):
                if canonical == "house_number":
                    has_house_number_mapping = True
                    house_number_source_col = src_col
                else:
                    user_remap[src_col] = canonical
        if user_remap:
            _log.info("Applying user column mapping: %s", user_remap)
            reader.fieldnames = [user_remap.get(h, h) for h in reader.fieldnames]

    # Remap German column aliases to canonical names (runs on remaining unmapped headers)
    # Track which canonical names are already claimed to avoid duplicates
    # (e.g. both Liegenschaft_Nr and Gebaude_Nr → building_erp_id)
    alias_remap: dict[str, str] = {}
    claimed_canonical: set[str] = set(h for h in reader.fieldnames if h in _EXPECTED_COLUMNS)
    # Track which original header was remapped to building_erp_id (for composite ID logic)
    building_erp_source_header: str | None = None
    for hdr in reader.fieldnames:
        if hdr not in _EXPECTED_COLUMNS and hdr in _COLUMN_ALIASES:
            canonical = _COLUMN_ALIASES[hdr]
            if canonical not in claimed_canonical:
                alias_remap[hdr] = canonical
                claimed_canonical.add(canonical)
                if canonical == "building_erp_id":
                    building_erp_source_header = hdr

    if alias_remap:
        _log.info("Remapping German headers: %s", alias_remap)
        # Rebuild reader with remapped fieldnames; unmapped duplicates keep original name
        new_fieldnames = [alias_remap.get(h, h) for h in reader.fieldnames]
        reader.fieldnames = new_fieldnames

    # Check required columns
    headers_set = set(reader.fieldnames)
    if "unit_id" not in headers_set:
        raise HTTPException(
            status_code=400,
            detail="Missing required column: unit_id",
        )

    has_building_erp_id_col = "building_erp_id" in headers_set

    # If building_erp_id column is missing, build lookups to infer it
    unit_to_building_erp: dict[str, str] = {}
    addr_to_building_erp: dict[str, str] = {}
    if not has_building_erp_id_col:
        _log.info("building_erp_id column missing — inferring from existing data")

        # 1) unit_id → building_erp_id via tickets
        lookup_stmt = (
            select(Ticket.unit_id, Building.erp_id)
            .join(Building, Ticket.building_id == Building.id)
            .where(
                Building.org_id == org_id,
                Ticket.unit_id.isnot(None),
            )
            .distinct()
        )
        lookup_result = await session.execute(lookup_stmt)
        for t_unit, b_erp in lookup_result.fetchall():
            if t_unit and b_erp:
                unit_to_building_erp[t_unit.strip()] = b_erp.strip()

        # 2) address → building_erp_id via existing buildings
        addr_stmt = select(Building.address, Building.erp_id).where(
            Building.org_id == org_id,
        )
        addr_result = await session.execute(addr_stmt)
        for addr, b_erp in addr_result.fetchall():
            if addr and b_erp:
                addr_to_building_erp[addr.strip().lower()] = b_erp.strip()

    def _parse_area(raw: str | None) -> float | None:
        """Parse a unit area value, handling German decimal comma."""
        if not raw:
            return None
        cleaned = raw.strip().replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _compose_address(row: dict) -> str | None:
        """Build a comparable address string from CSV row fields."""
        street = (row.get("street_address") or "").strip()
        zip_code = (row.get("zip_code") or "").strip()
        city = (row.get("city") or "").strip()
        if not street:
            return None
        parts = [street]
        if zip_code and city:
            parts.append(f"{zip_code} {city}")
        elif city:
            parts.append(city)
        return ", ".join(parts)

    # Track if Hausnummer column exists (Casavi German export splits street + house number)
    has_hausnummer_col = "Hausnummer" in set(reader.fieldnames or [])

    errors: list[str] = []
    created = 0
    updated = 0
    affected_building_erp_ids: set[str] = set()
    total_rows = 0

    for i, row in enumerate(reader, start=2):
        total_rows += 1

        # Concatenate Hausnummer onto street_address if both present
        if has_hausnummer_col:
            hausnr = (row.get("Hausnummer") or "").strip()
            street = (row.get("street_address") or "").strip()
            if street and hausnr:
                row["street_address"] = f"{street} {hausnr}"

        # Handle house_number pseudo-field from column_mapping
        if has_house_number_mapping and house_number_source_col:
            hausnr = (row.get(house_number_source_col) or "").strip()
            street = (row.get("street_address") or "").strip()
            if street and hausnr:
                row["street_address"] = f"{street} {hausnr}"

        unit_id = (row.get("unit_id") or "").strip()

        if not unit_id:
            errors.append(f"Row {i}: missing unit_id")
            continue

        # Resolve building_erp_id: portfolio_id override → column → alias table → ticket lookup → address match
        # When portfolio_id (e.g. Aareon WE_Nr) is present, it takes priority as the
        # property-level identifier — consistent with ticket ingestion where
        # Wirtschaftseinheit → building_id. This prevents sub-building numbers
        # (like Gebaude_Nr "001") from being used as the building identifier.
        #
        # Haufe axera special case: Gebaude_ID is property-scoped (not unique
        # across properties), so we compose "{portfolio_id}-{building_erp_id}".
        portfolio_id_val = (row.get("portfolio_id") or "").strip()
        if portfolio_id_val and has_building_erp_id_col:
            bld_col_val = (row.get("building_erp_id") or "").strip()
            if bld_col_val and building_erp_source_header in _COMPOSITE_BUILDING_COLUMNS:
                # Haufe: compose unique building ID from property + building
                building_erp_id = f"{portfolio_id_val}-{bld_col_val}"
            else:
                # Aareon/others: portfolio_id overrides building_erp_id
                building_erp_id = portfolio_id_val
        elif portfolio_id_val:
            building_erp_id = portfolio_id_val
        elif has_building_erp_id_col:
            building_erp_id = (row.get("building_erp_id") or "").strip()
            # Also check alias table: if the erp_id is an alias, resolve to canonical
            if building_erp_id:
                alias_stmt = select(BuildingErpAlias.erp_id, Building.erp_id).join(
                    Building, BuildingErpAlias.building_id == Building.id
                ).where(
                    BuildingErpAlias.org_id == org_id,
                    BuildingErpAlias.erp_id == building_erp_id,
                )
                alias_res = await session.execute(alias_stmt)
                alias_row = alias_res.first()
                if alias_row:
                    # Use the canonical building's erp_id for the unit_master record
                    building_erp_id = alias_row[1]
        else:
            building_erp_id = unit_to_building_erp.get(unit_id, "")
            if not building_erp_id:
                row_addr = _compose_address(row)
                if row_addr:
                    building_erp_id = addr_to_building_erp.get(row_addr.lower(), "")

        # Track resolved address so later rows at the same address also resolve
        if building_erp_id and not has_building_erp_id_col:
            row_addr = _compose_address(row)
            if row_addr:
                addr_to_building_erp[row_addr.lower()] = building_erp_id

        if not building_erp_id:
            errors.append(f"Row {i}: could not resolve building for unit_id '{unit_id}'")
            continue

        # Check if record already exists (upsert)
        stmt = select(UnitMaster).where(
            UnitMaster.org_id == org_id,
            UnitMaster.building_erp_id == building_erp_id,
            UnitMaster.unit_id == unit_id,
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        # Compute normalized floor/position
        raw_floor = (row.get("floor_level") or "").strip() or None
        raw_pos = (row.get("position") or "").strip() or None
        floor_n = normalize_floor_level(raw_floor)
        pos_n = normalize_position(raw_pos)
        # Fall back to unit_id parsing if either is None
        if floor_n is None or pos_n is None:
            fl, ps = parse_unit_position(unit_id, 99, 99)
            if floor_n is None:
                floor_n = fl
            if pos_n is None:
                pos_n = ps

        if existing:
            # Update existing record
            existing.street_address = (row.get("street_address") or "").strip() or existing.street_address
            existing.city = (row.get("city") or "").strip() or existing.city
            existing.zip_code = (row.get("zip_code") or "").strip() or existing.zip_code
            existing.tenant_id = _clean_tenant_value(row.get("tenant_id")) or existing.tenant_id
            existing.tenant_name = _clean_tenant_value(row.get("tenant_name")) or existing.tenant_name
            existing.tenant_email = _clean_tenant_value(row.get("tenant_email")) or existing.tenant_email
            existing.tenant_phone = _clean_tenant_value(row.get("tenant_phone")) or existing.tenant_phone
            existing.floor_level = raw_floor or existing.floor_level
            existing.position = raw_pos or existing.position
            existing.floor_normalized = floor_n
            existing.position_normalized = pos_n
            existing.portfolio_id = (row.get("portfolio_id") or "").strip() or existing.portfolio_id
            area_val = _parse_area(row.get("unit_area_sqm"))
            if area_val is not None:
                existing.unit_area_sqm = area_val
            affected_building_erp_ids.add(building_erp_id)
            updated += 1
        else:
            # Create new record
            record = UnitMaster(
                building_erp_id=building_erp_id,
                unit_id=unit_id,
                street_address=(row.get("street_address") or "").strip() or None,
                city=(row.get("city") or "").strip() or None,
                zip_code=(row.get("zip_code") or "").strip() or None,
                tenant_id=_clean_tenant_value(row.get("tenant_id")),
                tenant_name=_clean_tenant_value(row.get("tenant_name")),
                tenant_email=_clean_tenant_value(row.get("tenant_email")),
                tenant_phone=_clean_tenant_value(row.get("tenant_phone")),
                floor_level=raw_floor,
                position=raw_pos,
                floor_normalized=floor_n,
                position_normalized=pos_n,
                portfolio_id=(row.get("portfolio_id") or "").strip() or None,
                unit_area_sqm=_parse_area(row.get("unit_area_sqm")),
                org_id=org_id,
            )
            session.add(record)
            affected_building_erp_ids.add(building_erp_id)
            created += 1

    await session.flush()

    # Update building dimensions for affected buildings
    for erp_id in affected_building_erp_ids:
        bld_stmt = select(Building).where(
            Building.erp_id == erp_id,
            Building.org_id == org_id,
        )
        bld_result = await session.execute(bld_stmt)
        bld = bld_result.scalar_one_or_none()
        if bld:
            await update_building_dimensions(session, bld.id)

    # Auto-create buildings for building_erp_ids that don't exist yet
    buildings_created = 0
    erp_ids_stmt = (
        select(UnitMaster.building_erp_id)
        .where(UnitMaster.org_id == org_id)
        .distinct()
    )
    erp_ids_result = await session.execute(erp_ids_stmt)
    master_erp_ids = [r[0] for r in erp_ids_result.fetchall()]

    if master_erp_ids:
        # Find which erp_ids already have buildings (direct or via alias)
        existing_erp_stmt = select(Building.erp_id).where(
            Building.org_id == org_id,
            Building.erp_id.in_(master_erp_ids),
        )
        existing_erp_result = await session.execute(existing_erp_stmt)
        existing_erp_ids = {r[0] for r in existing_erp_result.fetchall()}

        alias_erp_stmt = select(BuildingErpAlias.erp_id).where(
            BuildingErpAlias.org_id == org_id,
            BuildingErpAlias.erp_id.in_(master_erp_ids),
        )
        alias_erp_result = await session.execute(alias_erp_stmt)
        existing_erp_ids.update(r[0] for r in alias_erp_result.fetchall())

        missing_erp_ids = [eid for eid in master_erp_ids if eid not in existing_erp_ids]

        for erp_id in missing_erp_ids:
            # Get address from master data for this building
            addr_stmt = select(UnitMaster).where(
                UnitMaster.org_id == org_id,
                UnitMaster.building_erp_id == erp_id,
            ).limit(1)
            addr_result = await session.execute(addr_stmt)
            master = addr_result.scalar_one_or_none()
            address = master.full_address if master else None
            if not address:
                address = f"Unknown - {erp_id}"

            new_building = Building(
                erp_id=erp_id,
                address=address,
                org_id=org_id,
            )
            session.add(new_building)
            buildings_created += 1

        await session.flush()

    # Enrich buildings that have "Unknown - X" addresses
    buildings_enriched = 0
    if master_erp_ids:
        # Find buildings with Unknown addresses (direct erp_id match)
        buildings_stmt = select(Building).where(
            Building.org_id == org_id,
            Building.erp_id.in_(master_erp_ids),
            Building.address.like("Unknown - %"),
        )
        buildings_result = await session.execute(buildings_stmt)

        for building in buildings_result.scalars():
            # Lookup address from master data
            addr_stmt = select(UnitMaster).where(
                UnitMaster.org_id == org_id,
                UnitMaster.building_erp_id == building.erp_id,
            ).limit(1)
            addr_result = await session.execute(addr_stmt)
            master = addr_result.scalar_one_or_none()
            if master and master.full_address:
                building.address = master.full_address
                buildings_enriched += 1

        # Also find buildings linked via aliases to master data erp_ids
        alias_buildings_stmt = (
            select(Building)
            .join(BuildingErpAlias, BuildingErpAlias.building_id == Building.id)
            .where(
                BuildingErpAlias.org_id == org_id,
                BuildingErpAlias.erp_id.in_(master_erp_ids),
                Building.address.like("Unknown - %"),
            )
        )
        alias_buildings_result = await session.execute(alias_buildings_stmt)
        for building in alias_buildings_result.scalars():
            # Find alias erp_id that matched
            alias_erp_stmt = select(BuildingErpAlias.erp_id).where(
                BuildingErpAlias.building_id == building.id,
                BuildingErpAlias.org_id == org_id,
                BuildingErpAlias.erp_id.in_(master_erp_ids),
            ).limit(1)
            alias_erp_result = await session.execute(alias_erp_stmt)
            alias_erp_row = alias_erp_result.first()
            if alias_erp_row:
                addr_stmt = select(UnitMaster).where(
                    UnitMaster.org_id == org_id,
                    UnitMaster.building_erp_id == alias_erp_row[0],
                ).limit(1)
                addr_result = await session.execute(addr_stmt)
                master = addr_result.scalar_one_or_none()
                if master and master.full_address:
                    building.address = master.full_address
                    buildings_enriched += 1

    await session.commit()

    return MasterDataUploadResponse(
        success=True,
        total_rows=total_rows,
        created=created,
        updated=updated,
        errors=errors[:50],
        buildings_created=buildings_created,
        buildings_enriched=buildings_enriched,
    )


@router.get("/units", response_model=UnitMasterListResponse)
async def list_master_data_units(
    session: DbSession,
    current_user: AdminUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    building_erp_id: str | None = None,
    search: str | None = None,
) -> UnitMasterListResponse:
    """List master data unit records with optional filters."""
    org_id = current_user.org_id

    base = select(UnitMaster).where(UnitMaster.org_id == org_id)
    count_base = select(func.count(UnitMaster.id)).where(UnitMaster.org_id == org_id)

    if building_erp_id:
        base = base.where(UnitMaster.building_erp_id == building_erp_id)
        count_base = count_base.where(UnitMaster.building_erp_id == building_erp_id)

    if search:
        search_filter = UnitMaster.unit_id.ilike(f"%{search}%") | UnitMaster.tenant_name.ilike(f"%{search}%")
        base = base.where(search_filter)
        count_base = count_base.where(search_filter)

    # Count
    total_result = await session.execute(count_base)
    total = total_result.scalar() or 0

    # Fetch page
    offset = (page - 1) * page_size
    items_result = await session.execute(
        base.order_by(UnitMaster.building_erp_id, UnitMaster.unit_id)
        .offset(offset)
        .limit(page_size)
    )

    items = [
        UnitMasterRecord(
            id=str(r.id),
            building_erp_id=r.building_erp_id,
            unit_id=r.unit_id,
            street_address=r.street_address,
            city=r.city,
            zip_code=r.zip_code,
            full_address=r.full_address,
            tenant_id=r.tenant_id,
            tenant_name=r.tenant_name,
            tenant_email=r.tenant_email,
            tenant_phone=r.tenant_phone,
            floor_level=r.floor_level,
            position=r.position,
            portfolio_id=r.portfolio_id,
            unit_area_sqm=r.unit_area_sqm,
        )
        for r in items_result.scalars()
    ]

    return UnitMasterListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/portfolio", response_model=PortfolioListResponse)
async def list_portfolio_buildings(
    session: DbSession,
    current_user: AdminUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: str | None = None,
) -> PortfolioListResponse:
    """List all buildings with master data coverage summary."""
    org_id = current_user.org_id

    # Base query for buildings
    base = select(Building).where(Building.org_id == org_id)
    count_base = select(func.count(Building.id)).where(Building.org_id == org_id)

    if search:
        search_filter = Building.erp_id.ilike(f"%{search}%") | Building.address.ilike(f"%{search}%")
        base = base.where(search_filter)
        count_base = count_base.where(search_filter)

    # Count
    total_result = await session.execute(count_base)
    total = total_result.scalar() or 0

    # Fetch page
    offset = (page - 1) * page_size
    buildings_result = await session.execute(
        base.order_by(Building.erp_id).offset(offset).limit(page_size)
    )
    buildings = list(buildings_result.scalars())

    if not buildings:
        return PortfolioListResponse(items=[], total=total, page=page, page_size=page_size)

    # Get aliases per building (fetch first — needed for master data query too)
    building_ids = [b.id for b in buildings]
    aliases_stmt = select(BuildingErpAlias).where(
        BuildingErpAlias.org_id == org_id,
        BuildingErpAlias.building_id.in_(building_ids),
    )
    aliases_result = await session.execute(aliases_stmt)
    alias_map: dict[uuid.UUID, list[BuildingErpAliasRecord]] = {}
    # Also build a reverse map: alias_erp_id → building_id for stats lookup
    erp_to_building: dict[str, uuid.UUID] = {}
    for a in aliases_result.scalars():
        alias_map.setdefault(a.building_id, []).append(
            BuildingErpAliasRecord(
                id=str(a.id),
                building_id=str(a.building_id),
                erp_id=a.erp_id,
                erp_system=a.erp_system,
                created_at=a.created_at.isoformat() if a.created_at else None,
            )
        )
        erp_to_building[a.erp_id] = a.building_id
    # Also map the canonical erp_id → building_id
    for b in buildings:
        erp_to_building.setdefault(b.erp_id, b.id)

    # Get master data counts using ALL erp_ids (canonical + aliases)
    all_erp_ids = list(erp_to_building.keys())
    # Count units_with_tenant as any row that has tenant_id OR tenant_name
    has_tenant = func.coalesce(UnitMaster.tenant_id, UnitMaster.tenant_name, UnitMaster.tenant_email)
    master_stats_stmt = (
        select(
            UnitMaster.building_erp_id,
            func.count(UnitMaster.id).label("unit_count"),
            func.count(has_tenant).label("units_with_tenant"),
        )
        .where(UnitMaster.org_id == org_id, UnitMaster.building_erp_id.in_(all_erp_ids))
        .group_by(UnitMaster.building_erp_id)
    )
    master_result = await session.execute(master_stats_stmt)
    # Aggregate stats per building_id (not per erp_id) so aliases roll up
    building_stats: dict[uuid.UUID, tuple[int, int]] = {}
    erp_ids_with_data: set[str] = set()
    for row in master_result.fetchall():
        erp_id_val, unit_count, tenant_count = row[0], row[1], row[2]
        erp_ids_with_data.add(erp_id_val)
        bld_id = erp_to_building.get(erp_id_val)
        if bld_id:
            prev = building_stats.get(bld_id, (0, 0))
            building_stats[bld_id] = (prev[0] + unit_count, prev[1] + tenant_count)

    items = [
        PortfolioBuildingRecord(
            building_id=str(b.id),
            erp_id=b.erp_id,
            address=b.address,
            unit_count=building_stats.get(b.id, (0, 0))[0],
            units_with_tenant=building_stats.get(b.id, (0, 0))[1],
            has_master_data=b.id in building_stats,
            erp_aliases=alias_map.get(b.id, []),
        )
        for b in buildings
    ]

    return PortfolioListResponse(items=items, total=total, page=page, page_size=page_size)


@router.delete("/units/{unit_master_id}")
async def delete_master_data_unit(
    session: DbSession,
    current_user: AdminUser,
    unit_master_id: str,
) -> dict:
    """Delete a single master data record."""
    require_tenant_user(current_user)

    try:
        record_uuid = uuid.UUID(unit_master_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Record not found")

    stmt = select(UnitMaster).where(
        UnitMaster.id == record_uuid,
        UnitMaster.org_id == current_user.org_id,
    )
    result = await session.execute(stmt)
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Record not found")

    await session.delete(record)
    await session.commit()
    return {"success": True}


def _parse_address(address: str) -> tuple[str | None, str | None, str | None]:
    """Parse a building address like 'Straße 12, 10115 Berlin' into (street, zip, city)."""
    if not address or address.startswith("Unknown"):
        return None, None, None
    # Expected format: "street, zip city" or "street, city"
    parts = [p.strip() for p in address.split(",", 1)]
    street = parts[0] if parts else None
    zip_code = None
    city = None
    if len(parts) > 1:
        remainder = parts[1].strip()
        # Try to split "12345 City" into zip + city
        tokens = remainder.split(" ", 1)
        if len(tokens) >= 2 and tokens[0].isdigit() and len(tokens[0]) == 5:
            zip_code = tokens[0]
            city = tokens[1]
        else:
            city = remainder
    return street, zip_code, city


# ---------------------------------------------------------------------------
#  Portfolio Sync — auto-populate master data from existing ticket/building data
# ---------------------------------------------------------------------------


@router.post("/sync-portfolio", response_model=SyncPortfolioResponse)
async def sync_portfolio(
    session: DbSession,
    current_user: AdminUser,
) -> SyncPortfolioResponse:
    """Auto-create unit_master entries for buildings that lack master data.

    Scans ticket unit_ids and building addresses to populate the master data
    table, ensuring every known building+unit combo is represented.
    """
    require_tenant_user(current_user)
    org_id = current_user.org_id

    # 1. Get all buildings in the org
    bld_stmt = select(Building).where(Building.org_id == org_id)
    bld_result = await session.execute(bld_stmt)
    buildings = list(bld_result.scalars())

    if not buildings:
        return SyncPortfolioResponse(success=True, buildings_synced=0, units_created=0)

    # 2. Get existing unit_master erp_ids (including via aliases)
    existing_stmt = (
        select(UnitMaster.building_erp_id, UnitMaster.unit_id)
        .where(UnitMaster.org_id == org_id)
    )
    existing_result = await session.execute(existing_stmt)
    existing_keys: set[tuple[str, str]] = {
        (r[0], r[1]) for r in existing_result.fetchall()
    }

    # 3. Build alias reverse map: alias_erp_id → canonical Building
    alias_stmt = select(BuildingErpAlias).where(BuildingErpAlias.org_id == org_id)
    alias_result = await session.execute(alias_stmt)
    alias_to_building: dict[str, uuid.UUID] = {}
    for a in alias_result.scalars():
        alias_to_building[a.erp_id] = a.building_id
    building_map = {b.id: b for b in buildings}

    # 4. Get all tickets with unit_ids in this org
    ticket_stmt = (
        select(Ticket.building_id, Ticket.unit_id)
        .where(Ticket.org_id == org_id, Ticket.unit_id.isnot(None))
        .distinct()
    )
    ticket_result = await session.execute(ticket_stmt)
    ticket_units: dict[uuid.UUID, set[str]] = {}
    for row in ticket_result.fetchall():
        bld_id, unit_id = row[0], row[1]
        if unit_id:
            ticket_units.setdefault(bld_id, set()).add(unit_id)

    units_created = 0
    buildings_synced = 0

    for building in buildings:
        building_touched = False
        erp_id = building.erp_id
        street, zip_code, city = _parse_address(building.address)

        # Get units from tickets for this building
        unit_ids_for_building = ticket_units.get(building.id, set())

        if unit_ids_for_building:
            for unit_id in unit_ids_for_building:
                if (erp_id, unit_id) not in existing_keys:
                    record = UnitMaster(
                        building_erp_id=erp_id,
                        unit_id=unit_id,
                        street_address=street,
                        city=city,
                        zip_code=zip_code,
                        org_id=org_id,
                    )
                    session.add(record)
                    existing_keys.add((erp_id, unit_id))
                    units_created += 1
                    building_touched = True
        else:
            # No ticket units — create one building-level entry
            sentinel_key = (erp_id, erp_id)
            if sentinel_key not in existing_keys:
                record = UnitMaster(
                    building_erp_id=erp_id,
                    unit_id=erp_id,
                    street_address=street,
                    city=city,
                    zip_code=zip_code,
                    org_id=org_id,
                )
                session.add(record)
                existing_keys.add(sentinel_key)
                units_created += 1
                building_touched = True

        if building_touched:
            buildings_synced += 1

    await session.commit()

    return SyncPortfolioResponse(
        success=True,
        buildings_synced=buildings_synced,
        units_created=units_created,
    )


# ---------------------------------------------------------------------------
#  Alias Management
# ---------------------------------------------------------------------------


@router.get("/aliases", response_model=AliasListResponse)
async def list_building_aliases(
    session: DbSession,
    current_user: AdminUser,
    building_id: str = Query(...),
) -> AliasListResponse:
    """List all ERP aliases for a building."""
    org_id = current_user.org_id

    try:
        building_uuid = uuid.UUID(building_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid building_id")

    stmt = select(BuildingErpAlias).where(
        BuildingErpAlias.org_id == org_id,
        BuildingErpAlias.building_id == building_uuid,
    )
    result = await session.execute(stmt)
    aliases = [
        BuildingErpAliasRecord(
            id=str(a.id),
            building_id=str(a.building_id),
            erp_id=a.erp_id,
            erp_system=a.erp_system,
            created_at=a.created_at.isoformat() if a.created_at else None,
        )
        for a in result.scalars()
    ]
    return AliasListResponse(aliases=aliases)


@router.post("/aliases", response_model=BuildingErpAliasRecord, status_code=201)
async def create_building_alias(
    session: DbSession,
    current_user: AdminUser,
    request: CreateAliasRequest,
) -> BuildingErpAliasRecord:
    """Manually add an ERP alias to a building."""
    require_tenant_user(current_user)
    org_id = current_user.org_id

    try:
        building_uuid = uuid.UUID(request.building_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid building_id")

    # Verify building exists in org
    bld_stmt = select(Building).where(
        Building.id == building_uuid,
        Building.org_id == org_id,
    )
    bld_result = await session.execute(bld_stmt)
    if not bld_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Building not found")

    # Check for existing alias with same erp_id in org
    dup_stmt = select(BuildingErpAlias).where(
        BuildingErpAlias.org_id == org_id,
        BuildingErpAlias.erp_id == request.erp_id,
    )
    dup_result = await session.execute(dup_stmt)
    if dup_result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="An alias with this ERP ID already exists in this organization")

    alias = BuildingErpAlias(
        building_id=building_uuid,
        erp_id=request.erp_id,
        erp_system=request.erp_system,
        org_id=org_id,
    )
    session.add(alias)
    await session.flush()
    await session.commit()

    return BuildingErpAliasRecord(
        id=str(alias.id),
        building_id=str(alias.building_id),
        erp_id=alias.erp_id,
        erp_system=alias.erp_system,
        created_at=alias.created_at.isoformat() if alias.created_at else None,
    )


@router.delete("/aliases/{alias_id}")
async def delete_building_alias(
    session: DbSession,
    current_user: AdminUser,
    alias_id: str,
) -> dict:
    """Remove an ERP alias."""
    require_tenant_user(current_user)

    try:
        alias_uuid = uuid.UUID(alias_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Alias not found")

    stmt = select(BuildingErpAlias).where(
        BuildingErpAlias.id == alias_uuid,
        BuildingErpAlias.org_id == current_user.org_id,
    )
    result = await session.execute(stmt)
    alias = result.scalar_one_or_none()

    if not alias:
        raise HTTPException(status_code=404, detail="Alias not found")

    await session.delete(alias)
    await session.commit()
    return {"success": True}


# ---------------------------------------------------------------------------
#  Building Merge
# ---------------------------------------------------------------------------


@router.post("/merge", response_model=MergeBuildingsResponse)
async def merge_buildings(
    session: DbSession,
    current_user: AdminUser,
    request: MergeBuildingsRequest,
) -> MergeBuildingsResponse:
    """Merge two buildings: move all data to canonical, delete duplicate.

    Moves tickets, building_assignments, unit_master records, and aliases
    from the duplicate building to the canonical building.
    """
    require_tenant_user(current_user)
    org_id = current_user.org_id

    try:
        canonical_uuid = uuid.UUID(request.canonical_building_id)
        duplicate_uuid = uuid.UUID(request.duplicate_building_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid building ID")

    if canonical_uuid == duplicate_uuid:
        raise HTTPException(status_code=400, detail="Cannot merge a building with itself")

    # Verify both buildings exist in org
    canonical_stmt = select(Building).where(Building.id == canonical_uuid, Building.org_id == org_id)
    duplicate_stmt = select(Building).where(Building.id == duplicate_uuid, Building.org_id == org_id)
    canonical_result = await session.execute(canonical_stmt)
    duplicate_result = await session.execute(duplicate_stmt)
    canonical = canonical_result.scalar_one_or_none()
    duplicate = duplicate_result.scalar_one_or_none()

    if not canonical:
        raise HTTPException(status_code=404, detail="Canonical building not found")
    if not duplicate:
        raise HTTPException(status_code=404, detail="Duplicate building not found")

    # All moves use raw SQL UPDATE/DELETE to bypass ORM cascade issues
    # (Building.erp_aliases has cascade="all, delete-orphan" which conflicts
    # with manual alias reassignment).
    dup_erp_id = duplicate.erp_id

    # 1. Move tickets from duplicate to canonical
    ticket_update = (
        update(Ticket)
        .where(Ticket.building_id == duplicate_uuid)
        .values(building_id=canonical_uuid)
    )
    ticket_result = await session.execute(ticket_update)
    tickets_moved = ticket_result.rowcount

    # 2. Move building_assignments — delete conflicts first (same user on both)
    from sqlalchemy import delete as sa_delete

    conflict_users_stmt = (
        select(BuildingAssignment.user_id)
        .where(BuildingAssignment.building_id == duplicate_uuid)
        .intersect(
            select(BuildingAssignment.user_id)
            .where(BuildingAssignment.building_id == canonical_uuid)
        )
    )
    conflict_users = await session.execute(conflict_users_stmt)
    conflict_user_ids = [r[0] for r in conflict_users.fetchall()]
    if conflict_user_ids:
        await session.execute(
            sa_delete(BuildingAssignment).where(
                BuildingAssignment.building_id == duplicate_uuid,
                BuildingAssignment.user_id.in_(conflict_user_ids),
            )
        )
    await session.execute(
        update(BuildingAssignment)
        .where(BuildingAssignment.building_id == duplicate_uuid)
        .values(building_id=canonical_uuid)
    )

    # 3. Move dispatch_tasks from duplicate to canonical
    await session.execute(
        update(DispatchTask)
        .where(DispatchTask.building_id == duplicate_uuid)
        .values(building_id=canonical_uuid)
    )

    # 4. Move warranty_certificates from duplicate to canonical
    await session.execute(
        update(WarrantyCertificate)
        .where(WarrantyCertificate.building_id == duplicate_uuid)
        .values(building_id=canonical_uuid)
    )

    # 5. Move unit_master records — delete conflicts first (same unit_id)
    conflict_units_stmt = (
        select(UnitMaster.unit_id)
        .where(UnitMaster.org_id == org_id, UnitMaster.building_erp_id == dup_erp_id)
        .intersect(
            select(UnitMaster.unit_id)
            .where(UnitMaster.org_id == org_id, UnitMaster.building_erp_id == canonical.erp_id)
        )
    )
    conflict_units = await session.execute(conflict_units_stmt)
    conflict_unit_ids = [r[0] for r in conflict_units.fetchall()]
    if conflict_unit_ids:
        await session.execute(
            sa_delete(UnitMaster).where(
                UnitMaster.org_id == org_id,
                UnitMaster.building_erp_id == dup_erp_id,
                UnitMaster.unit_id.in_(conflict_unit_ids),
            )
        )
    unit_update = (
        update(UnitMaster)
        .where(UnitMaster.org_id == org_id, UnitMaster.building_erp_id == dup_erp_id)
        .values(building_erp_id=canonical.erp_id)
    )
    unit_result = await session.execute(unit_update)
    units_moved = unit_result.rowcount

    # 6. Move aliases via SQL — delete conflicts, then reassign remaining
    conflict_alias_erps_stmt = (
        select(BuildingErpAlias.erp_id)
        .where(BuildingErpAlias.building_id == duplicate_uuid, BuildingErpAlias.org_id == org_id)
        .intersect(
            select(BuildingErpAlias.erp_id)
            .where(BuildingErpAlias.building_id == canonical_uuid, BuildingErpAlias.org_id == org_id)
        )
    )
    conflict_aliases = await session.execute(conflict_alias_erps_stmt)
    conflict_erp_ids = [r[0] for r in conflict_aliases.fetchall()]
    if conflict_erp_ids:
        await session.execute(
            sa_delete(BuildingErpAlias).where(
                BuildingErpAlias.building_id == duplicate_uuid,
                BuildingErpAlias.org_id == org_id,
                BuildingErpAlias.erp_id.in_(conflict_erp_ids),
            )
        )

    alias_update = (
        update(BuildingErpAlias)
        .where(BuildingErpAlias.building_id == duplicate_uuid, BuildingErpAlias.org_id == org_id)
        .values(building_id=canonical_uuid)
    )
    alias_result = await session.execute(alias_update)
    aliases_moved = alias_result.rowcount

    # Ensure the duplicate's erp_id becomes an alias of canonical
    dup_erp_exists_stmt = select(BuildingErpAlias.id).where(
        BuildingErpAlias.org_id == org_id,
        BuildingErpAlias.erp_id == dup_erp_id,
    )
    dup_erp_exists = await session.execute(dup_erp_exists_stmt)
    if not dup_erp_exists.scalar_one_or_none():
        new_alias = BuildingErpAlias(
            building_id=canonical_uuid,
            erp_id=dup_erp_id,
            org_id=org_id,
        )
        session.add(new_alias)
        aliases_moved += 1

    _log.info(
        "Building merge: canonical=%s (%s) absorbed duplicate=%s (%s) — "
        "tickets=%d, aliases=%d, units=%d",
        canonical_uuid, canonical.erp_id,
        duplicate_uuid, dup_erp_id,
        tickets_moved, aliases_moved, units_moved,
    )

    # 7. Delete the duplicate building via raw SQL (bypasses ORM cascade)
    await session.execute(
        sa_delete(Building).where(Building.id == duplicate_uuid)
    )

    await session.commit()

    return MergeBuildingsResponse(
        success=True,
        tickets_moved=tickets_moved,
        aliases_moved=aliases_moved,
        units_moved=units_moved,
    )
