"""Fuzzy column name matching for unknown ERP schemas."""

from dataclasses import dataclass, field

from thefuzz import fuzz, process

from src.services.csv_handler.column_maps import COLUMN_MAP_REGISTRY


def _build_reference_corpus() -> dict[str, str]:
    """Build a flattened corpus of all known column names → canonical fields."""
    corpus: dict[str, str] = {}
    for column_map in COLUMN_MAP_REGISTRY.values():
        for source_col, canonical in column_map.items():
            # Keep first mapping found (avoids overwriting)
            if source_col not in corpus:
                corpus[source_col] = canonical
    return corpus


# Pre-built reference corpus
REFERENCE_CORPUS = _build_reference_corpus()


@dataclass
class FuzzyMatch:
    """A single fuzzy match result."""

    source_column: str
    canonical_field: str
    confidence: int
    matched_reference: str


@dataclass
class FuzzyMatchResult:
    """Result of fuzzy column matching."""

    auto_mapped: list[FuzzyMatch] = field(default_factory=list)
    needs_confirmation: list[FuzzyMatch] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)


def fuzzy_match_columns(
    unknown_headers: list[str],
    confidence_threshold: int = 60,
    auto_threshold: int = 85,
    reference_corpus: dict[str, str] | None = None,
) -> FuzzyMatchResult:
    """
    Match unknown CSV column headers to canonical fields using fuzzy string matching.

    Args:
        unknown_headers: List of column header names from the unknown CSV
        confidence_threshold: Minimum score to consider a match (default 60)
        auto_threshold: Score at or above which matches are auto-accepted (default 85)
        reference_corpus: Optional custom corpus {reference_name: canonical_field}.
            Defaults to the ticket REFERENCE_CORPUS when not provided.

    Returns:
        FuzzyMatchResult with auto_mapped, needs_confirmation, and unmatched lists
    """
    corpus = reference_corpus if reference_corpus is not None else REFERENCE_CORPUS
    result = FuzzyMatchResult()
    reference_names = list(corpus.keys())

    if not reference_names:
        result.unmatched = list(unknown_headers)
        return result

    # Track which canonical fields have been assigned to avoid duplicates
    assigned_canonicals: set[str] = set()

    for header in unknown_headers:
        # Use process.extractBests for multi-match scoring
        matches = process.extractBests(
            header,
            reference_names,
            scorer=fuzz.ratio,
            score_cutoff=confidence_threshold,
            limit=3,
        )

        if not matches:
            result.unmatched.append(header)
            continue

        best_match_name, best_score = matches[0][0], matches[0][1]
        canonical = corpus[best_match_name]

        # Skip if this canonical field is already assigned
        if canonical in assigned_canonicals:
            # Try next best match
            found_alt = False
            for match_name, score in matches[1:]:
                alt_canonical = corpus[match_name]
                if alt_canonical not in assigned_canonicals and score >= confidence_threshold:
                    canonical = alt_canonical
                    best_match_name = match_name
                    best_score = score
                    found_alt = True
                    break
            if not found_alt:
                result.unmatched.append(header)
                continue

        match = FuzzyMatch(
            source_column=header,
            canonical_field=canonical,
            confidence=best_score,
            matched_reference=best_match_name,
        )

        if best_score >= auto_threshold:
            result.auto_mapped.append(match)
        else:
            result.needs_confirmation.append(match)

        assigned_canonicals.add(canonical)

    return result
