"""Ghost ticket detection service.

Identifies recurring maintenance issues ("ghost tickets") that may indicate
underlying problems requiring root cause analysis.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from src.config import get_settings
from src.services.nlp.pii_redactor import get_nlp_model
from src.services.nlp.taxonomy import MaintenanceCategory, are_categories_related
from src.utils.unit_parser import parse_unit_position


@dataclass
class TicketData:
    """Ticket data for ghost detection."""

    id: uuid.UUID
    building_id: uuid.UUID
    unit_id: str | None
    category: MaintenanceCategory
    description: str
    created_at: datetime
    floor_count: int = 5
    units_per_floor: int = 4


@dataclass
class GhostDetectionResult:
    """Result of ghost detection for a ticket."""

    is_ghost: bool
    related_ticket_ids: list[str]
    similarity_scores: dict[str, float]
    confidence: float
    riser_linked_ids: list[str] | None = None


def compute_text_similarity(text1: str, text2: str) -> float:
    """
    Compute semantic similarity between two texts using spaCy vectors.

    Args:
        text1: First text
        text2: Second text

    Returns:
        Similarity score between 0.0 and 1.0
    """
    nlp = get_nlp_model()

    doc1 = nlp(text1)
    doc2 = nlp(text2)

    # Use spaCy's built-in similarity (based on word vectors)
    try:
        similarity = doc1.similarity(doc2)
        # Clamp to [0, 1] range
        return max(0.0, min(1.0, similarity))
    except Exception:
        # Fallback if vectors not available
        return 0.0


def detect_ghost_ticket(
    ticket: TicketData,
    historical_tickets: list[TicketData],
    window_days: int | None = None,
    similarity_threshold: float | None = None,
) -> GhostDetectionResult:
    """
    Detect if a ticket is a "ghost" (recurring issue).

    Criteria for ghost detection:
    1. Same building_id (and unit_id if specified)
    2. Same or related category
    3. Within 90-day rolling window
    4. Text similarity > 0.85

    Args:
        ticket: The ticket to check
        historical_tickets: Previous tickets to compare against
        window_days: Detection window in days (default from settings)
        similarity_threshold: Minimum similarity score (default from settings)

    Returns:
        GhostDetectionResult with detection outcome and related tickets
    """
    settings = get_settings()
    window_days = window_days or settings.ghost_detection_window_days
    similarity_threshold = similarity_threshold or settings.ghost_similarity_threshold

    # Calculate window boundary
    window_start = ticket.created_at - timedelta(days=window_days)

    related_tickets: list[str] = []
    similarity_scores: dict[str, float] = {}

    for hist_ticket in historical_tickets:
        # Skip self-comparison
        if hist_ticket.id == ticket.id:
            continue

        # Check time window
        if hist_ticket.created_at < window_start:
            continue

        if hist_ticket.created_at >= ticket.created_at:
            continue

        # Check building match
        if hist_ticket.building_id != ticket.building_id:
            continue

        # Check unit match (if both have unit_id, they must match)
        if ticket.unit_id and hist_ticket.unit_id:
            if ticket.unit_id != hist_ticket.unit_id:
                continue

        # Check category relationship
        try:
            ticket_cat = (
                MaintenanceCategory(ticket.category)
                if isinstance(ticket.category, str)
                else ticket.category
            )
            hist_cat = (
                MaintenanceCategory(hist_ticket.category)
                if isinstance(hist_ticket.category, str)
                else hist_ticket.category
            )
        except ValueError:
            # Unknown categories, skip
            continue

        if not are_categories_related(ticket_cat, hist_cat):
            continue

        # Check text similarity
        similarity = compute_text_similarity(ticket.description, hist_ticket.description)

        if similarity >= similarity_threshold:
            ticket_id_str = str(hist_ticket.id)
            related_tickets.append(ticket_id_str)
            similarity_scores[ticket_id_str] = similarity

    # --- Vertical Riser Correlation ---
    # Tickets in the same building, different units, same column position,
    # and related categories may indicate vertical propagation (e.g. pipe riser leak).
    riser_linked: list[str] = []
    riser_similarity_threshold = 0.5  # Lower threshold for riser candidates

    if ticket.unit_id:
        _, ticket_col = parse_unit_position(
            ticket.unit_id, ticket.floor_count, ticket.units_per_floor
        )
        if ticket_col > 0:
            for hist_ticket in historical_tickets:
                if hist_ticket.id == ticket.id:
                    continue
                if hist_ticket.building_id != ticket.building_id:
                    continue
                if not hist_ticket.unit_id or hist_ticket.unit_id == ticket.unit_id:
                    continue
                if hist_ticket.created_at < window_start:
                    continue
                if hist_ticket.created_at >= ticket.created_at:
                    continue

                _, hist_col = parse_unit_position(
                    hist_ticket.unit_id, hist_ticket.floor_count, hist_ticket.units_per_floor
                )
                if hist_col != ticket_col or hist_col == 0:
                    continue

                # Check category relationship
                try:
                    t_cat = (
                        MaintenanceCategory(ticket.category)
                        if isinstance(ticket.category, str)
                        else ticket.category
                    )
                    h_cat = (
                        MaintenanceCategory(hist_ticket.category)
                        if isinstance(hist_ticket.category, str)
                        else hist_ticket.category
                    )
                except ValueError:
                    continue

                if not are_categories_related(t_cat, h_cat):
                    continue

                # Use lower similarity threshold for riser candidates
                sim = compute_text_similarity(ticket.description, hist_ticket.description)
                if sim >= riser_similarity_threshold:
                    riser_linked.append(str(hist_ticket.id))

    is_ghost = len(related_tickets) > 0

    # Calculate confidence based on number of matches and similarity scores
    if related_tickets:
        avg_similarity = sum(similarity_scores.values()) / len(similarity_scores)
        match_factor = min(1.0, len(related_tickets) / 3)  # Cap at 3 matches
        confidence = (avg_similarity * 0.7) + (match_factor * 0.3)
    else:
        confidence = 0.0

    return GhostDetectionResult(
        is_ghost=is_ghost,
        related_ticket_ids=related_tickets,
        similarity_scores=similarity_scores,
        confidence=confidence,
        riser_linked_ids=riser_linked or None,
    )


def detect_ghost_tickets_batch(
    tickets: list[TicketData],
    window_days: int | None = None,
    similarity_threshold: float | None = None,
) -> dict[uuid.UUID, GhostDetectionResult]:
    """
    Detect ghost tickets in a batch of tickets.

    Processes tickets chronologically to build up historical context.

    Args:
        tickets: List of tickets to process
        window_days: Detection window in days
        similarity_threshold: Minimum similarity score

    Returns:
        Dictionary mapping ticket IDs to their ghost detection results
    """
    # Sort by creation date
    sorted_tickets = sorted(tickets, key=lambda t: t.created_at)

    results: dict[uuid.UUID, GhostDetectionResult] = {}
    historical: list[TicketData] = []

    for ticket in sorted_tickets:
        # Detect ghost against historical tickets
        result = detect_ghost_ticket(
            ticket=ticket,
            historical_tickets=historical,
            window_days=window_days,
            similarity_threshold=similarity_threshold,
        )
        results[ticket.id] = result

        # Add to historical for next iterations
        historical.append(ticket)

    return results


def find_ghost_clusters(
    results: dict[uuid.UUID, GhostDetectionResult],
) -> list[set[str]]:
    """
    Find clusters of related ghost tickets.

    Builds connected components from ghost relationships.

    Args:
        results: Ghost detection results for all tickets

    Returns:
        List of clusters (sets of ticket IDs)
    """
    # Build adjacency from ghost relationships
    adjacency: dict[str, set[str]] = {}

    for ticket_id, result in results.items():
        ticket_id_str = str(ticket_id)

        if result.is_ghost:
            if ticket_id_str not in adjacency:
                adjacency[ticket_id_str] = set()

            for related_id in result.related_ticket_ids:
                adjacency[ticket_id_str].add(related_id)

                if related_id not in adjacency:
                    adjacency[related_id] = set()
                adjacency[related_id].add(ticket_id_str)

    # Find connected components using DFS
    visited: set[str] = set()
    clusters: list[set[str]] = []

    for node in adjacency:
        if node not in visited:
            cluster: set[str] = set()
            stack = [node]

            while stack:
                current = stack.pop()
                if current not in visited:
                    visited.add(current)
                    cluster.add(current)
                    stack.extend(adjacency.get(current, set()) - visited)

            if len(cluster) > 1:
                clusters.append(cluster)

    return clusters
