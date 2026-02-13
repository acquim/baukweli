"""CSV processing with auto-detection and column mapping."""

import csv
import io
from dataclasses import dataclass
from typing import BinaryIO

from src.services.csv_handler.column_maps import ERPSystem, map_columns
from src.services.csv_handler.schema_detector import (
    detect_delimiter,
    detect_encoding,
    detect_erp_system,
)


@dataclass
class CSVProcessingResult:
    """Result of CSV processing."""

    rows: list[dict[str, str | None]]
    erp_system: ERPSystem
    encoding: str
    delimiter: str
    total_rows: int
    valid_rows: int
    errors: list[str]


def process_csv(
    file: BinaryIO | bytes,
    force_erp: ERPSystem | None = None,
    force_encoding: str | None = None,
    force_delimiter: str | None = None,
) -> CSVProcessingResult:
    """
    Process a CSV file with auto-detection of encoding, delimiter, and schema.

    Args:
        file: Binary file object or bytes
        force_erp: Override ERP system detection
        force_encoding: Override encoding detection
        force_delimiter: Override delimiter detection

    Returns:
        CSVProcessingResult with mapped rows and metadata
    """
    # Read raw bytes
    if isinstance(file, bytes):
        raw_bytes = file
    else:
        raw_bytes = file.read()

    # Detect encoding
    encoding = force_encoding or detect_encoding(raw_bytes)

    # Decode content
    try:
        content = raw_bytes.decode(encoding)
    except UnicodeDecodeError:
        # Fallback to latin-1 which accepts all byte values
        content = raw_bytes.decode("latin-1")
        encoding = "latin-1"

    # Split into lines for analysis
    lines = content.splitlines()

    if not lines:
        return CSVProcessingResult(
            rows=[],
            erp_system=ERPSystem.UNKNOWN,
            encoding=encoding,
            delimiter=";",
            total_rows=0,
            valid_rows=0,
            errors=["Empty file"],
        )

    # Detect delimiter
    delimiter = force_delimiter or detect_delimiter(lines[:10])

    # Parse CSV
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)

    # Get headers
    headers = reader.fieldnames or []

    if not headers:
        return CSVProcessingResult(
            rows=[],
            erp_system=ERPSystem.UNKNOWN,
            encoding=encoding,
            delimiter=delimiter,
            total_rows=0,
            valid_rows=0,
            errors=["No headers found"],
        )

    # Detect ERP system
    erp_system = force_erp or detect_erp_system(headers)

    # Process rows
    rows: list[dict[str, str | None]] = []
    errors: list[str] = []
    total_rows = 0

    for i, row in enumerate(reader, start=2):  # Start at 2 (header is 1)
        total_rows += 1
        try:
            mapped = map_columns(row, erp_system)

            # Validate required fields
            if not mapped.get("description") and not mapped.get("ticket_id"):
                errors.append(f"Row {i}: Missing both description and ticket_id")
                continue

            rows.append(mapped)

        except Exception as e:
            errors.append(f"Row {i}: {e!s}")

    return CSVProcessingResult(
        rows=rows,
        erp_system=erp_system,
        encoding=encoding,
        delimiter=delimiter,
        total_rows=total_rows,
        valid_rows=len(rows),
        errors=errors,
    )


def validate_csv_structure(
    file: BinaryIO | bytes,
) -> dict[str, str | list[str] | bool]:
    """
    Validate a CSV file structure without full processing.

    Returns metadata about the file.

    Args:
        file: Binary file object or bytes

    Returns:
        Dictionary with validation results
    """
    # Read raw bytes
    if isinstance(file, bytes):
        raw_bytes = file
    else:
        raw_bytes = file.read()
        file.seek(0)  # Reset for potential reuse

    encoding = detect_encoding(raw_bytes)

    try:
        content = raw_bytes.decode(encoding)
    except UnicodeDecodeError:
        return {
            "valid": False,
            "error": "Unable to decode file",
            "encoding": "unknown",
        }

    lines = content.splitlines()
    if not lines:
        return {
            "valid": False,
            "error": "Empty file",
            "encoding": encoding,
        }

    delimiter = detect_delimiter(lines[:10])

    # Parse just the header
    reader = csv.reader(io.StringIO(lines[0]), delimiter=delimiter)
    headers = next(reader, [])

    erp_system = detect_erp_system(headers)

    return {
        "valid": True,
        "encoding": encoding,
        "delimiter": delimiter,
        "erp_system": erp_system.value,
        "headers": headers,
        "row_count": len(lines) - 1,  # Exclude header
    }
