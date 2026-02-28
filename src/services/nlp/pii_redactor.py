"""PII redaction service using spaCy for German text."""

import re
from functools import lru_cache

import spacy
from spacy.language import Language

from src.config import get_settings

# German phone number patterns
PHONE_PATTERNS = [
    # International format with country code
    r"\+\d{1,3}[\s\-]?\(?\d?\)?\d{1,4}[\s\-]?\d{2,8}[\s\-]?\d{0,8}",  # +xx formats
    # Standard German formats
    r"\+49[\s\-]?\(?0?\)?[\s\-]?\d{2,4}[\s\-]?\d{3,8}[\s\-]?\d{0,8}",  # +49 (0)xx formats
    r"0049[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{3,8}[\s\-]?\d{0,8}",  # 0049 formats
    r"\(0\d{2,4}\)[\s\-]?\d{3,8}[\s\-]?\d{0,8}",  # (0xxx) xxx xxxx
    r"0\d{2,4}[\s\-/]?\d{3,8}[\s\-/]?\d{0,8}",  # 0xxx xxxxxxx
    # Mobile patterns
    r"01[5-7]\d{1,2}[\s\-]?\d{6,9}",  # German mobile
]

# Email pattern
EMAIL_PATTERN = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"

# German address patterns (street with house number)
ADDRESS_PATTERNS = [
    r"\b[A-ZÄÖÜ][a-zäöüß]+(?:straße|str\.|weg|platz|allee|ring|gasse)\s+\d+[a-zA-Z]?\b",
]

# Redaction markers
REDACTION_MARKERS = {
    "PER": "[NAME_REDACTED]",
    "phone": "[PHONE_REDACTED]",
    "email": "[EMAIL_REDACTED]",
    "address": "[ADDRESS_REDACTED]",
}


@lru_cache(maxsize=1)
def get_nlp_model() -> Language:
    """Get cached spaCy German model."""
    settings = get_settings()
    try:
        return spacy.load(settings.spacy_model)
    except OSError:
        # Model not installed, download it
        from spacy.cli import download

        download(settings.spacy_model)
        return spacy.load(settings.spacy_model)


def redact_pii(text: str) -> str:
    """
    Redact personally identifiable information from German text.

    Uses spaCy NER for person names and regex for phone/email patterns.

    Args:
        text: The input text potentially containing PII

    Returns:
        Text with PII replaced by redaction markers
    """
    if not text:
        return text

    result = text

    # Phase 1: Regex-based redaction (do this first to avoid NER confusion)

    # Redact emails
    result = re.sub(EMAIL_PATTERN, REDACTION_MARKERS["email"], result)

    # Redact phone numbers
    for pattern in PHONE_PATTERNS:
        result = re.sub(pattern, REDACTION_MARKERS["phone"], result)

    # Redact addresses (optional, can be noisy)
    for pattern in ADDRESS_PATTERNS:
        result = re.sub(pattern, REDACTION_MARKERS["address"], result, flags=re.IGNORECASE)

    # Phase 2: spaCy NER for person names
    nlp = get_nlp_model()
    doc = nlp(result)

    # Build replacements (process in reverse order to maintain positions)
    replacements = []
    for ent in doc.ents:
        if ent.label_ == "PER":  # Person entities
            # Skip if entity spans the entire text (likely a false positive on
            # short technical terms like "E-Check")
            if ent.start_char == 0 and ent.end_char == len(result):
                continue
            replacements.append((ent.start_char, ent.end_char, REDACTION_MARKERS["PER"]))

    # Apply replacements in reverse order
    for start, end, replacement in sorted(replacements, reverse=True):
        result = result[:start] + replacement + result[end:]

    return result


def redact_pii_batch(texts: list[str]) -> list[str]:
    """
    Redact PII from multiple texts efficiently using batch processing.

    Args:
        texts: List of texts to redact

    Returns:
        List of redacted texts
    """
    if not texts:
        return []

    nlp = get_nlp_model()

    # Pre-process with regex
    preprocessed = []
    for text in texts:
        if not text:
            preprocessed.append("")
            continue

        result = text

        # Redact emails
        result = re.sub(EMAIL_PATTERN, REDACTION_MARKERS["email"], result)

        # Redact phone numbers
        for pattern in PHONE_PATTERNS:
            result = re.sub(pattern, REDACTION_MARKERS["phone"], result)

        # Redact addresses
        for pattern in ADDRESS_PATTERNS:
            result = re.sub(pattern, REDACTION_MARKERS["address"], result, flags=re.IGNORECASE)

        preprocessed.append(result)

    # Batch process with spaCy
    results = []
    for doc, original in zip(nlp.pipe(preprocessed), preprocessed, strict=False):
        result = original

        # Build replacements for person entities
        replacements = []
        for ent in doc.ents:
            if ent.label_ == "PER":
                if ent.start_char == 0 and ent.end_char == len(result):
                    continue
                replacements.append((ent.start_char, ent.end_char, REDACTION_MARKERS["PER"]))

        # Apply replacements in reverse order
        for start, end, replacement in sorted(replacements, reverse=True):
            result = result[:start] + replacement + result[end:]

        results.append(result)

    return results
