"""German date and datetime parsing utilities."""

import re
from datetime import datetime, timezone

from dateutil import parser as dateutil_parser

# German month names mapping
GERMAN_MONTHS = {
    "januar": 1,
    "jan": 1,
    "februar": 2,
    "feb": 2,
    "märz": 3,
    "mär": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "mai": 5,
    "juni": 6,
    "jun": 6,
    "juli": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "oktober": 10,
    "okt": 10,
    "november": 11,
    "nov": 11,
    "dezember": 12,
    "dez": 12,
}

# Common German date formats
GERMAN_DATE_PATTERNS = [
    # DD.MM.YYYY HH:MM:SS
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s+(\d{1,2}):(\d{2}):?(\d{2})?",
    # DD.MM.YYYY HH:MM
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s+(\d{1,2}):(\d{2})",
    # DD.MM.YYYY
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})",
    # DD.MM.YY
    r"(\d{1,2})\.(\d{1,2})\.(\d{2})",
]


def parse_german_date(date_string: str) -> datetime | None:
    """
    Parse a German-formatted date string into a datetime object.

    Handles various German date formats including:
    - DD.MM.YYYY
    - DD.MM.YYYY HH:MM
    - DD.MM.YYYY HH:MM:SS
    - Dates with German month names

    Args:
        date_string: The date string to parse

    Returns:
        datetime object with UTC timezone, or None if parsing fails
    """
    if not date_string or not date_string.strip():
        return None

    date_string = date_string.strip()

    # Try German dot-separated format first (most common in German ERP exports)
    for pattern in GERMAN_DATE_PATTERNS:
        match = re.match(pattern, date_string)
        if match:
            groups = match.groups()
            try:
                day = int(groups[0])
                month = int(groups[1])
                year = int(groups[2])

                # Handle 2-digit years
                if year < 100:
                    year = 2000 + year if year < 50 else 1900 + year

                hour = int(groups[3]) if len(groups) > 3 and groups[3] else 0
                minute = int(groups[4]) if len(groups) > 4 and groups[4] else 0
                second = int(groups[5]) if len(groups) > 5 and groups[5] else 0

                return datetime(
                    year=year,
                    month=month,
                    day=day,
                    hour=hour,
                    minute=minute,
                    second=second,
                    tzinfo=timezone.utc,
                )
            except (ValueError, IndexError):
                continue

    # Try replacing German month names
    date_lower = date_string.lower()
    for german_month, month_num in GERMAN_MONTHS.items():
        if german_month in date_lower:
            date_lower = date_lower.replace(german_month, str(month_num))
            break

    # Fallback to dateutil parser
    try:
        parsed = dateutil_parser.parse(date_lower, dayfirst=True)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (ValueError, TypeError):
        return None


def parse_datetime_flexible(date_string: str) -> datetime:
    """
    Parse a datetime string with flexible format handling.

    Falls back to current time if parsing fails.

    Args:
        date_string: The date string to parse

    Returns:
        datetime object with UTC timezone
    """
    result = parse_german_date(date_string)
    if result is None:
        return datetime.now(timezone.utc)
    return result
