"""Column mappings for different ERP systems."""

from enum import Enum


class ERPSystem(str, Enum):
    """Supported ERP systems."""

    IMMOWARE24 = "immoware24"
    HAUFE = "haufe"
    UNKNOWN = "unknown"


# Canonical field names used internally
CANONICAL_FIELDS = {
    "ticket_id": "ticket_id",
    "building_id": "building_id",
    "unit_id": "unit_id",
    "description": "description",
    "category": "category",
    "created_at": "created_at",
    "status": "status",
    "address": "address",
    "reporter_name": "reporter_name",
    "reporter_phone": "reporter_phone",
    "reporter_email": "reporter_email",
}

# Immoware24 column mappings
IMMOWARE24_COLUMNS = {
    "Belegnummer": "ticket_id",
    "Vorgangsnummer": "ticket_id",  # Alternative
    "Objektnr": "building_id",
    "Objekt-Nr": "building_id",
    "Objekt-Nr.": "building_id",
    "Objektnummer": "building_id",
    "Einheit": "unit_id",
    "Einheitnr": "unit_id",
    "Einheit-Nr": "unit_id",
    "Einheitennummer": "unit_id",
    "Beschreibung": "description",
    "Meldungstext": "description",
    "Schadensbeschreibung": "description",
    "Gewerk": "category",
    "Kategorie": "category",
    "Schadensart": "category",
    "Erstellt am": "created_at",
    "Erstelldatum": "created_at",
    "Meldedatum": "created_at",
    "Datum": "created_at",
    "Status": "status",
    "Vorgangsstatus": "status",
    "Adresse": "address",
    "Objektadresse": "address",
    "Straße": "address",
    "Name": "reporter_name",
    "Meldername": "reporter_name",
    "Mieter": "reporter_name",
    "Telefon": "reporter_phone",
    "Telefonnummer": "reporter_phone",
    "Tel": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
    "Mail": "reporter_email",
}

# Haufe column mappings
HAUFE_COLUMNS = {
    "Ticket-ID": "ticket_id",
    "TicketID": "ticket_id",
    "Ticket-Nr": "ticket_id",
    "Ticketnummer": "ticket_id",
    "Objekt-Nr": "building_id",
    "Objekt-Nr.": "building_id",
    "ObjektNr": "building_id",
    "Objektnummer": "building_id",
    "Einheit-Nr": "unit_id",
    "Einheit-Nr.": "unit_id",
    "EinheitNr": "unit_id",
    "Wohnung": "unit_id",
    "Beschreibung": "description",
    "Meldung": "description",
    "Text": "description",
    "Problembeschreibung": "description",
    "Kategorie": "category",
    "Art": "category",
    "Typ": "category",
    "Erstellt am": "created_at",
    "Erstellungsdatum": "created_at",
    "Datum": "created_at",
    "Angelegt am": "created_at",
    "Status": "status",
    "Bearbeitungsstatus": "status",
    "Adresse": "address",
    "Objektadresse": "address",
    "Anschrift": "address",
    "Melder": "reporter_name",
    "Name": "reporter_name",
    "Kontakt": "reporter_name",
    "Telefon": "reporter_phone",
    "Rückrufnummer": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
}

# Header signatures for auto-detection
IMMOWARE24_SIGNATURES = {"Belegnummer", "Vorgangsnummer", "Gewerk", "Objektnr"}
HAUFE_SIGNATURES = {"Ticket-ID", "Erstellt am", "Kategorie", "Objekt-Nr"}


def get_column_mapping(erp_system: ERPSystem) -> dict[str, str]:
    """Get the column mapping for a specific ERP system."""
    if erp_system == ERPSystem.IMMOWARE24:
        return IMMOWARE24_COLUMNS
    elif erp_system == ERPSystem.HAUFE:
        return HAUFE_COLUMNS
    else:
        return {}


def map_columns(row: dict[str, str], erp_system: ERPSystem) -> dict[str, str | None]:
    """
    Map ERP-specific column names to canonical field names.

    Args:
        row: Dictionary with original column names
        erp_system: The detected ERP system

    Returns:
        Dictionary with canonical field names
    """
    mapping = get_column_mapping(erp_system)
    result: dict[str, str | None] = {field: None for field in CANONICAL_FIELDS.values()}

    for original_col, value in row.items():
        canonical = mapping.get(original_col)
        if canonical and value:
            # If we already have a value, only override if new value is non-empty
            if result.get(canonical) is None:
                result[canonical] = value.strip()

    return result
