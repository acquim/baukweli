"""Aareon Wodis XML-to-JSON transformer."""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field


# Mapping from Aareon XML element names to canonical fields
AAREON_XML_FIELD_MAP = {
    "Meldungsnummer": "ticket_id",
    "MeldungsNr": "ticket_id",
    "MeldungNr": "ticket_id",
    "Wirtschaftseinheit": "building_id",
    "WENr": "building_id",
    "Verwaltungseinheit": "unit_id",
    "VENr": "unit_id",
    "Nutzeinheit": "unit_id",
    "Meldungstext": "description",
    "Beschreibung": "description",
    "Schadenstext": "description",
    "Gewerk": "category",
    "Schadensart": "category",
    "Leistungsart": "category",
    "Eingangsdatum": "created_at",
    "Meldedatum": "created_at",
    "Erfassungsdatum": "created_at",
    "Status": "status",
    "Meldungsstatus": "status",
    "Adresse": "address",
    "Objektadresse": "address",
    "Mieter": "reporter_name",
    "Meldername": "reporter_name",
    "Telefon": "reporter_phone",
    "EMail": "reporter_email",
    "Email": "reporter_email",
    "Mieternummer": "tenant_id",
}

# Required fields for a valid row
REQUIRED_FIELDS = {"description", "building_id"}


@dataclass
class XMLProcessingResult:
    """Result of XML processing."""

    rows: list[dict[str, str | None]]
    erp_system: str
    total: int
    valid: int
    errors: list[str] = field(default_factory=list)


def _strip_namespace(tag: str) -> str:
    """Remove XML namespace prefix from a tag."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def parse_aareon_xml(xml_bytes: bytes) -> XMLProcessingResult:
    """
    Parse Aareon Wodis XML export into canonical rows.

    Expects a root element containing <Meldung> child elements,
    each with sub-elements mapping to ticket fields.

    Args:
        xml_bytes: Raw XML content

    Returns:
        XMLProcessingResult with parsed rows and stats
    """
    from src.services.csv_handler.column_maps import CANONICAL_FIELDS

    errors: list[str] = []
    rows: list[dict[str, str | None]] = []

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        return XMLProcessingResult(
            rows=[],
            erp_system="aareon_wodis",
            total=0,
            valid=0,
            errors=[f"XML parse error: {e!s}"],
        )

    # Find all <Meldung> elements (with or without namespace)
    meldung_elements = root.findall("Meldung")
    if not meldung_elements:
        # Try with namespace wildcard
        meldung_elements = root.findall(".//{*}Meldung")
    if not meldung_elements:
        # Try as direct children with any tag containing "Meldung"
        meldung_elements = [
            child for child in root
            if "Meldung" in _strip_namespace(child.tag)
        ]
    if not meldung_elements:
        # The root itself might be a single Meldung, or children are the records
        # Try treating all direct children as records
        meldung_elements = list(root)

    total = len(meldung_elements)

    for i, meldung in enumerate(meldung_elements, start=1):
        row: dict[str, str | None] = {f: None for f in CANONICAL_FIELDS.values()}

        for child in meldung:
            tag = _strip_namespace(child.tag)
            canonical = AAREON_XML_FIELD_MAP.get(tag)
            if canonical and child.text and child.text.strip():
                if row.get(canonical) is None:
                    row[canonical] = child.text.strip()

        # Validate required fields
        missing = [f for f in REQUIRED_FIELDS if not row.get(f)]
        if missing:
            errors.append(f"Record {i}: Missing required fields: {', '.join(missing)}")
            continue

        rows.append(row)

    return XMLProcessingResult(
        rows=rows,
        erp_system="aareon_wodis",
        total=total,
        valid=len(rows),
        errors=errors,
    )
