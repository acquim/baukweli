"""ERP system schema auto-detection from CSV headers."""

from src.services.csv_handler.column_maps import (
    ERPSystem,
    SIGNATURE_MAP,
    UNIQUE_IDENTIFIERS,
)


def detect_erp_system(headers: list[str]) -> ERPSystem:
    """
    Auto-detect the ERP system from CSV column headers.

    Uses signature matching to identify ERP exports across 6 supported systems.

    Args:
        headers: List of column header names from the CSV

    Returns:
        Detected ERPSystem enum value
    """
    headers_set = set(headers)

    # Count signature matches for each system
    match_counts: dict[ERPSystem, int] = {}
    for erp, signatures in SIGNATURE_MAP.items():
        count = len(headers_set & signatures)
        if count >= 2:
            match_counts[erp] = count

    # Return the system with the most matches (require at least 2)
    if match_counts:
        best = max(match_counts, key=lambda e: match_counts[e])
        # Check for ties — if another system has the same count, use unique identifiers
        best_count = match_counts[best]
        ties = [e for e, c in match_counts.items() if c == best_count]
        if len(ties) == 1:
            return best
        # Resolve ties using unique identifiers
        for erp in ties:
            unique_ids = UNIQUE_IDENTIFIERS.get(erp, set())
            if headers_set & unique_ids:
                return erp
        return best

    # Fallback: check for unique identifiers with single match
    for erp, unique_ids in UNIQUE_IDENTIFIERS.items():
        if headers_set & unique_ids:
            return erp

    return ERPSystem.UNKNOWN


def detect_delimiter(sample_lines: list[str]) -> str:
    """
    Detect the CSV delimiter from sample lines.

    German exports commonly use semicolons instead of commas.

    Args:
        sample_lines: First few lines of the CSV file

    Returns:
        Detected delimiter character
    """
    if not sample_lines:
        return ";"  # Default to semicolon for German

    # Common delimiters in order of preference for German exports
    delimiters = [";", ",", "\t", "|"]

    # Count occurrences in first non-empty line (header)
    header_line = ""
    for line in sample_lines:
        if line.strip():
            header_line = line
            break

    if not header_line:
        return ";"

    # Find delimiter with most consistent count across lines
    delimiter_scores: dict[str, int] = {}

    for delim in delimiters:
        counts = [line.count(delim) for line in sample_lines if line.strip()]
        if counts and min(counts) > 0:
            # Score based on consistency (all lines have same count) and count itself
            if len(set(counts)) == 1:
                delimiter_scores[delim] = counts[0] * 10  # Bonus for consistency
            else:
                delimiter_scores[delim] = min(counts)

    if delimiter_scores:
        return max(delimiter_scores.keys(), key=lambda d: delimiter_scores[d])

    return ";"


def detect_encoding(raw_bytes: bytes) -> str:
    """
    Detect the encoding of CSV file content.

    German exports often use CP1252 (Windows-1252) or Latin-1.

    Args:
        raw_bytes: Raw file bytes

    Returns:
        Detected encoding name
    """
    # Try common German encodings in order of preference
    encodings = ["utf-8", "utf-8-sig", "cp1252", "latin-1", "iso-8859-1"]

    for encoding in encodings:
        try:
            decoded = raw_bytes.decode(encoding)
            # Verify by checking for common German characters
            if any(c in decoded for c in "äöüÄÖÜß"):
                return encoding
            # If no German chars but decoding succeeded, still valid
            return encoding
        except (UnicodeDecodeError, LookupError):
            continue

    # Fallback
    return "utf-8"
