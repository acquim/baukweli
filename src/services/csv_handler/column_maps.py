"""Column mappings for different ERP systems."""

from enum import Enum


class ERPSystem(str, Enum):
    """Supported ERP systems."""

    IMMOWARE24 = "immoware24"
    HAUFE = "haufe"
    AAREON_WODIS = "aareon_wodis"
    DOMUS_4000 = "domus_4000"
    IX_HAUS = "ix_haus"
    CASAVI = "casavi"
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
    "tenant_id": "tenant_id",
    "vendor_id": "vendor_id",
    "cost": "cost",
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

# Aareon Wodis Sigma column mappings
AAREON_WODIS_COLUMNS = {
    "Meldungsnr": "ticket_id",
    "Meldungsnummer": "ticket_id",
    "Schadensnr": "ticket_id",
    "Wirtschaftseinheit": "building_id",
    "WE-Nr": "building_id",
    "WE-Nummer": "building_id",
    "Objektnummer": "building_id",
    "Verwaltungseinheit": "unit_id",
    "VE-Nr": "unit_id",
    "Nutzeinheit": "unit_id",
    "NE-Nr": "unit_id",
    "Meldungstext": "description",
    "Beschreibung": "description",
    "Schadensbeschreibung": "description",
    "Schadenstext": "description",
    "Gewerk": "category",
    "Schadensart": "category",
    "Leistungsart": "category",
    "Eingangsdatum": "created_at",
    "Meldedatum": "created_at",
    "Erfassungsdatum": "created_at",
    "Datum": "created_at",
    "Status": "status",
    "Meldungsstatus": "status",
    "Bearbeitungsstand": "status",
    "Adresse": "address",
    "Objektadresse": "address",
    "Lage": "address",
    "Mieter": "reporter_name",
    "Meldername": "reporter_name",
    "Name": "reporter_name",
    "Telefon": "reporter_phone",
    "Rückrufnummer": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
    "Mieternummer": "tenant_id",
    "Mieter-Nr": "tenant_id",
}

# Domus 4000 column mappings
DOMUS_4000_COLUMNS = {
    # Maintenance-order module (Auftragsverwaltung)
    "Auftragsnummer": "ticket_id",
    "Auftrags-Nr": "ticket_id",
    "Vorgangsnr": "ticket_id",
    "Hausnummer": "building_id",
    "Haus-Nr": "building_id",
    "Objektnr": "building_id",
    "Objektkennzeichen": "building_id",
    "Wohnungsnr": "unit_id",
    "Wohnungsnummer": "unit_id",
    "Whg-Nr": "unit_id",
    "Nutzeinheit": "unit_id",
    "Auftragstext": "description",
    "Beschreibung": "description",
    "Mangelbeschreibung": "description",
    "Schadenstext": "description",
    "Handwerkerleistung": "category",
    "Gewerk": "category",
    "Leistungsart": "category",
    "Auftragsdatum": "created_at",
    "Erfasst am": "created_at",
    "Datum": "created_at",
    "Eingangsdatum": "created_at",
    "Auftragsstatus": "status",
    "Status": "status",
    "Anschrift": "address",
    "Adresse": "address",
    "Objektadresse": "address",
    "Melder": "reporter_name",
    "Bewohner": "reporter_name",
    "Name": "reporter_name",
    "Telefon": "reporter_phone",
    "Tel": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
    "Mieternr": "tenant_id",
    "Bewohnernr": "tenant_id",
    # Standard export variant (per Domus 4000 documentation)
    "Vorgangsnummer": "ticket_id",
    "Objekt": "building_id",
    "Einheit": "unit_id",
    "AdressenLFN": "vendor_id",
    "Betrag netto": "cost",
    # Billing module (Belegverwaltung)
    "ObjektNr": "building_id",
    "EinheitNr": "unit_id",
    "BelegText": "description",
    "GewerkCode": "category",
    "BelegDatum": "created_at",
    "ZahlStatus": "status",
    "ZahlungsStatus": "status",
    "Zahlungsstatus": "status",
    "Belegdatum": "created_at",
    "KreditorNr": "vendor_id",
    "KreditorLFN": "vendor_id",
    "BetragNetto": "cost",
}

# iX-Haus column mappings
IX_HAUS_COLUMNS = {
    "Ticketnr": "ticket_id",
    "Ticket-Nr": "ticket_id",
    "Ticketnummer": "ticket_id",
    "Vorgangsnr": "ticket_id",
    "Objekt": "building_id",
    "Objekt-Nr": "building_id",
    "Objektnr": "building_id",
    "Liegenschaft": "building_id",
    "Flaeche": "unit_id",
    "Flaechen-Nr": "unit_id",
    "Flaechennr": "unit_id",
    "Mieteinheit": "unit_id",
    "ME-Nr": "unit_id",
    "Problembeschreibung": "description",
    "Mangel": "description",
    "Beschreibung": "description",
    "Schadenstext": "description",
    "Kategorie": "category",
    "Gewerk": "category",
    "Fachbereich": "category",
    "Erfassungsdatum": "created_at",
    "Erstellt am": "created_at",
    "Datum": "created_at",
    "Ticketstatus": "status",
    "Status": "status",
    "Objektanschrift": "address",
    "Adresse": "address",
    "Anschrift": "address",
    "Melder": "reporter_name",
    "Name": "reporter_name",
    "Ansprechpartner": "reporter_name",
    "Telefon": "reporter_phone",
    "Rufnummer": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
    "Mieternr": "tenant_id",
    "Mieter-Nr": "tenant_id",
}

# Casavi column mappings
CASAVI_COLUMNS = {
    "Vorgang-Nr": "ticket_id",
    "Vorgangsnummer": "ticket_id",
    "Ticket-ID": "ticket_id",
    "Ticket-Nr": "ticket_id",
    "Objekt-ID": "building_id",
    "Objektnummer": "building_id",
    "Objekt": "building_id",
    "Einheit-ID": "unit_id",
    "Einheitnummer": "unit_id",
    "Einheit": "unit_id",
    "Wohnung": "unit_id",
    "Nachricht": "description",
    "Vorgangstext": "description",
    "Beschreibung": "description",
    "Meldungstext": "description",
    "Thema": "category",
    "Kategorie": "category",
    "Vorgangstyp": "category",
    "Erstellt": "created_at",
    "Erstelldatum": "created_at",
    "Datum": "created_at",
    "Erstellt am": "created_at",
    "Vorgangsstatus": "status",
    "Status": "status",
    "Objektadresse": "address",
    "Adresse": "address",
    "Absender": "reporter_name",
    "Erstellt von": "reporter_name",
    "Name": "reporter_name",
    "Bewohner": "reporter_name",
    "Telefon": "reporter_phone",
    "Telefonnummer": "reporter_phone",
    "E-Mail": "reporter_email",
    "Email": "reporter_email",
    "Bewohner-ID": "tenant_id",
    "Mieter-ID": "tenant_id",
}

# Header signatures for auto-detection
IMMOWARE24_SIGNATURES = {"Belegnummer", "Vorgangsnummer", "Gewerk", "Objektnr"}
HAUFE_SIGNATURES = {"Ticket-ID", "Erstellt am", "Kategorie", "Objekt-Nr"}
AAREON_WODIS_SIGNATURES = {"Wirtschaftseinheit", "Meldungsnr", "Verwaltungseinheit", "Meldungstext"}
DOMUS_4000_SIGNATURES = {"Auftragsnummer", "Hausnummer", "Auftragstext", "Handwerkerleistung", "BelegDatum", "Belegdatum", "BelegText", "GewerkCode", "AdressenLFN"}
IX_HAUS_SIGNATURES = {"Liegenschaft", "Flaeche", "Fachbereich", "Ticketnr"}
CASAVI_SIGNATURES = {"Vorgang-Nr", "Nachricht", "Absender", "Thema"}

# Signature map for iterative detection
SIGNATURE_MAP = {
    ERPSystem.IMMOWARE24: IMMOWARE24_SIGNATURES,
    ERPSystem.HAUFE: HAUFE_SIGNATURES,
    ERPSystem.AAREON_WODIS: AAREON_WODIS_SIGNATURES,
    ERPSystem.DOMUS_4000: DOMUS_4000_SIGNATURES,
    ERPSystem.IX_HAUS: IX_HAUS_SIGNATURES,
    ERPSystem.CASAVI: CASAVI_SIGNATURES,
}

# Unique fallback identifiers per ERP system
UNIQUE_IDENTIFIERS = {
    ERPSystem.IMMOWARE24: {"Belegnummer"},
    ERPSystem.HAUFE: {"Ticket-ID"},
    ERPSystem.AAREON_WODIS: {"Wirtschaftseinheit", "Meldungsnr"},
    ERPSystem.DOMUS_4000: {"Auftragsnummer", "Hausnummer", "Objektkennzeichen", "BelegDatum", "BelegText", "AdressenLFN"},
    ERPSystem.IX_HAUS: {"Liegenschaft", "Fachbereich"},
    ERPSystem.CASAVI: {"Vorgang-Nr", "Nachricht", "Absender"},
}

# Column mapping registry
COLUMN_MAP_REGISTRY = {
    ERPSystem.IMMOWARE24: IMMOWARE24_COLUMNS,
    ERPSystem.HAUFE: HAUFE_COLUMNS,
    ERPSystem.AAREON_WODIS: AAREON_WODIS_COLUMNS,
    ERPSystem.DOMUS_4000: DOMUS_4000_COLUMNS,
    ERPSystem.IX_HAUS: IX_HAUS_COLUMNS,
    ERPSystem.CASAVI: CASAVI_COLUMNS,
}


def get_column_mapping(erp_system: ERPSystem) -> dict[str, str]:
    """Get the column mapping for a specific ERP system."""
    return COLUMN_MAP_REGISTRY.get(erp_system, {})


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


def map_columns_custom(row: dict[str, str], custom_mapping: dict[str, str]) -> dict[str, str | None]:
    """
    Map columns using a custom mapping (from fuzzy matcher / user confirmation).

    Args:
        row: Dictionary with original column names
        custom_mapping: Dict of {source_column: canonical_field}

    Returns:
        Dictionary with canonical field names
    """
    result: dict[str, str | None] = {field: None for field in CANONICAL_FIELDS.values()}

    for original_col, value in row.items():
        canonical = custom_mapping.get(original_col)
        if canonical and canonical in CANONICAL_FIELDS and value:
            if result.get(canonical) is None:
                result[canonical] = value.strip()

    return result
