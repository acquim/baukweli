"""NLP-based category normalization for German maintenance tickets."""

from src.services.nlp.taxonomy import (
    CATEGORY_KEYWORDS,
    CATEGORY_PRIORITY,
    MaintenanceCategory,
)


def normalize_category(text: str, raw_category: str | None = None) -> MaintenanceCategory:
    """
    Normalize a maintenance ticket description to a standard category.

    Uses substring matching for German compound words with length-based weighting.
    Priority-based conflict resolution when multiple categories match.

    Algorithm:
    1. For each category, scan text for keyword substrings
    2. Calculate effective weight: base_weight + (len(keyword) * 0.1)
    3. Sum scores per category
    4. If multiple categories match, use priority to resolve conflicts

    Args:
        text: The ticket description text (in German)
        raw_category: Optional raw category from ERP system

    Returns:
        Normalized MaintenanceCategory enum value
    """
    if not text:
        return MaintenanceCategory.UNKNOWN

    # Normalize text for matching (lowercase, keep German characters)
    text_lower = text.lower()

    # Also consider raw_category if provided
    combined_text = text_lower
    if raw_category:
        combined_text = f"{text_lower} {raw_category.lower()}"

    # Score each category
    category_scores: dict[MaintenanceCategory, float] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0

        for keyword, base_weight in keywords.items():
            # Substring matching for compound words
            if keyword in combined_text:
                # Length-based weighting: longer matches are more specific
                effective_weight = base_weight + (len(keyword) * 0.1)
                score += effective_weight

        if score > 0:
            category_scores[category] = score

    if not category_scores:
        return MaintenanceCategory.UNKNOWN

    # Find the highest scoring category
    max_score = max(category_scores.values())

    # Get all categories with the max score (for tie-breaking)
    top_categories = [cat for cat, score in category_scores.items() if score == max_score]

    if len(top_categories) == 1:
        return top_categories[0]

    # Tie-breaking: use priority
    top_categories.sort(key=lambda c: CATEGORY_PRIORITY.get(c, 0), reverse=True)
    return top_categories[0]


def get_category_confidence(
    text: str, raw_category: str | None = None
) -> tuple[MaintenanceCategory, float]:
    """
    Get the normalized category with a confidence score.

    Args:
        text: The ticket description text
        raw_category: Optional raw category from ERP

    Returns:
        Tuple of (category, confidence) where confidence is 0.0-1.0
    """
    if not text:
        return MaintenanceCategory.UNKNOWN, 0.0

    text_lower = text.lower()
    combined_text = text_lower
    if raw_category:
        combined_text = f"{text_lower} {raw_category.lower()}"

    category_scores: dict[MaintenanceCategory, float] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0
        for keyword, base_weight in keywords.items():
            if keyword in combined_text:
                effective_weight = base_weight + (len(keyword) * 0.1)
                score += effective_weight
        if score > 0:
            category_scores[category] = score

    if not category_scores:
        return MaintenanceCategory.UNKNOWN, 0.0

    total_score = sum(category_scores.values())
    max_score = max(category_scores.values())

    # Find winning category
    top_categories = [cat for cat, score in category_scores.items() if score == max_score]
    top_categories.sort(key=lambda c: CATEGORY_PRIORITY.get(c, 0), reverse=True)
    winner = top_categories[0]

    # Confidence is the proportion of total score held by the winner
    confidence = max_score / total_score if total_score > 0 else 0.0

    return winner, min(confidence, 1.0)
