"""Tests for the ghost ticket detector."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from src.services.ghost_detector.detector import (
    GhostDetectionResult,
    TicketData,
    compute_text_similarity,
    detect_ghost_ticket,
    detect_ghost_tickets_batch,
    find_ghost_clusters,
)
from src.services.nlp.taxonomy import MaintenanceCategory


def make_ticket(
    building_id: uuid.UUID,
    category: str,
    description: str,
    days_ago: int = 0,
    unit_id: str | None = None,
    floor_count: int = 5,
    units_per_floor: int = 4,
) -> TicketData:
    """Helper to create test ticket data."""
    return TicketData(
        id=uuid.uuid4(),
        building_id=building_id,
        unit_id=unit_id,
        category=category,
        description=description,
        created_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
        floor_count=floor_count,
        units_per_floor=units_per_floor,
    )


class TestTextSimilarity:
    """Tests for text similarity computation."""

    def test_identical_texts_high_similarity(self):
        """Identical texts should have similarity close to 1.0."""
        text = "Heizung im Bad funktioniert nicht"
        similarity = compute_text_similarity(text, text)
        assert similarity > 0.99

    def test_similar_texts_moderate_similarity(self):
        """Similar texts should have moderate similarity."""
        text1 = "Heizung im Bad funktioniert nicht"
        text2 = "Heizung im Badezimmer ist kaputt"
        similarity = compute_text_similarity(text1, text2)
        assert 0.5 < similarity < 1.0

    def test_different_texts_low_similarity(self):
        """Different texts should have low similarity."""
        text1 = "Heizung im Bad funktioniert nicht"
        text2 = "Dach ist undicht wegen Sturm"
        similarity = compute_text_similarity(text1, text2)
        assert similarity < 0.7


class TestGhostDetection:
    """Tests for ghost ticket detection."""

    def test_no_historical_tickets(self):
        """No historical tickets means no ghost detection."""
        building_id = uuid.uuid4()
        ticket = make_ticket(building_id, "MEP_HEATING", "Heizung kaputt")

        result = detect_ghost_ticket(ticket, [])

        assert result.is_ghost is False
        assert len(result.related_ticket_ids) == 0

    def test_different_building_not_ghost(self):
        """Tickets from different buildings are not ghosts."""
        building1 = uuid.uuid4()
        building2 = uuid.uuid4()

        current = make_ticket(building1, "MEP_HEATING", "Heizung kaputt", days_ago=0)
        historical = make_ticket(building2, "MEP_HEATING", "Heizung kaputt", days_ago=30)

        result = detect_ghost_ticket(current, [historical])

        assert result.is_ghost is False

    def test_outside_window_not_ghost(self):
        """Tickets outside 90-day window are not ghosts."""
        building_id = uuid.uuid4()

        current = make_ticket(building_id, "MEP_HEATING", "Heizung kaputt", days_ago=0)
        historical = make_ticket(building_id, "MEP_HEATING", "Heizung kaputt", days_ago=100)

        result = detect_ghost_ticket(current, [historical], window_days=90)

        assert result.is_ghost is False

    def test_same_building_same_category_within_window_is_ghost(self):
        """Similar tickets in same building within window are ghosts."""
        building_id = uuid.uuid4()

        current = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung im Bad wird nicht warm",
            days_ago=0,
        )
        historical = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung im Badezimmer funktioniert nicht",
            days_ago=30,
        )

        result = detect_ghost_ticket(current, [historical], similarity_threshold=0.5)

        assert result.is_ghost is True
        assert len(result.related_ticket_ids) == 1

    def test_unrelated_category_not_ghost(self):
        """Tickets with unrelated categories are not ghosts."""
        building_id = uuid.uuid4()

        current = make_ticket(building_id, "MEP_HEATING", "Heizung kaputt", days_ago=0)
        historical = make_ticket(building_id, "MEP_ELEVATOR", "Aufzug defekt", days_ago=30)

        result = detect_ghost_ticket(current, [historical])

        assert result.is_ghost is False

    def test_related_categories_can_be_ghost(self):
        """Related categories (e.g., mold and plumbing) can be ghosts."""
        building_id = uuid.uuid4()

        current = make_ticket(
            building_id,
            "LEGAL_MOLD",
            "Schimmelbildung im Bad wegen Feuchtigkeit",
            days_ago=0,
        )
        historical = make_ticket(
            building_id,
            "MEP_PLUMBING",
            "Wasserschaden im Bad verursacht Feuchtigkeit",
            days_ago=30,
        )

        result = detect_ghost_ticket(current, [historical], similarity_threshold=0.3)

        # LEGAL_MOLD and MEP_PLUMBING are related
        assert result.is_ghost is True

    def test_unit_id_filtering(self):
        """Different unit IDs should not be ghosts when both specified."""
        building_id = uuid.uuid4()

        current = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung kaputt",
            days_ago=0,
            unit_id="WE01",
        )
        historical = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung kaputt",
            days_ago=30,
            unit_id="WE02",
        )

        result = detect_ghost_ticket(current, [historical])

        assert result.is_ghost is False

    def test_same_unit_id_is_ghost(self):
        """Same unit ID tickets can be ghosts."""
        building_id = uuid.uuid4()

        # Use very similar text since small spaCy model has limited similarity
        current = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung im Bad defekt und wird nicht warm",
            days_ago=0,
            unit_id="WE01",
        )
        historical = make_ticket(
            building_id,
            "MEP_HEATING",
            "Heizung im Bad defekt und wird nicht warm",
            days_ago=30,
            unit_id="WE01",
        )

        # Use low threshold since small spaCy model doesn't have word vectors
        result = detect_ghost_ticket(current, [historical], similarity_threshold=0.3)

        assert result.is_ghost is True


class TestBatchGhostDetection:
    """Tests for batch ghost detection."""

    def test_batch_processes_chronologically(self):
        """Batch detection should process tickets in order."""
        building_id = uuid.uuid4()

        tickets = [
            make_ticket(building_id, "MEP_HEATING", "Heizung kaputt", days_ago=60),
            make_ticket(building_id, "MEP_HEATING", "Heizung defekt", days_ago=30),
            make_ticket(building_id, "MEP_HEATING", "Heizung geht nicht", days_ago=0),
        ]

        results = detect_ghost_tickets_batch(tickets, similarity_threshold=0.3)

        # First ticket: no ghost (no history)
        assert results[tickets[0].id].is_ghost is False

        # Second ticket: ghost (first ticket in history)
        # (depends on similarity threshold)

        # Third ticket: ghost (both previous tickets in history)
        assert results[tickets[2].id].is_ghost is True


class TestGhostClusters:
    """Tests for ghost cluster finding."""

    def test_no_ghosts_no_clusters(self):
        """No ghosts means no clusters."""
        results = {
            uuid.uuid4(): GhostDetectionResult(
                is_ghost=False,
                related_ticket_ids=[],
                similarity_scores={},
                confidence=0.0,
            )
        }

        clusters = find_ghost_clusters(results)
        assert len(clusters) == 0

    def test_single_ghost_pair_forms_cluster(self):
        """A ghost with one related ticket forms a cluster."""
        id1 = uuid.uuid4()
        id2 = uuid.uuid4()

        results = {
            id1: GhostDetectionResult(
                is_ghost=False,
                related_ticket_ids=[],
                similarity_scores={},
                confidence=0.0,
            ),
            id2: GhostDetectionResult(
                is_ghost=True,
                related_ticket_ids=[str(id1)],
                similarity_scores={str(id1): 0.9},
                confidence=0.9,
            ),
        }

        clusters = find_ghost_clusters(results)
        assert len(clusters) == 1
        assert str(id1) in clusters[0]
        assert str(id2) in clusters[0]

    def test_chain_of_ghosts_forms_single_cluster(self):
        """Chain of related ghosts forms single cluster."""
        id1 = uuid.uuid4()
        id2 = uuid.uuid4()
        id3 = uuid.uuid4()

        results = {
            id1: GhostDetectionResult(
                is_ghost=False,
                related_ticket_ids=[],
                similarity_scores={},
                confidence=0.0,
            ),
            id2: GhostDetectionResult(
                is_ghost=True,
                related_ticket_ids=[str(id1)],
                similarity_scores={str(id1): 0.9},
                confidence=0.9,
            ),
            id3: GhostDetectionResult(
                is_ghost=True,
                related_ticket_ids=[str(id2)],
                similarity_scores={str(id2): 0.9},
                confidence=0.9,
            ),
        }

        clusters = find_ghost_clusters(results)
        assert len(clusters) == 1
        assert len(clusters[0]) == 3


class TestRiserCorrelation:
    """Tests for vertical riser correlation in ghost detection."""

    def test_same_column_different_floors_detected(self):
        """Tickets in same column but different floors should be riser-linked."""
        building = uuid.uuid4()

        # Unit 101 = floor 1, position 1; unit 201 = floor 2, position 1
        old_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasserschaden an der Decke",
            days_ago=30, unit_id="101",
        )
        new_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasser tropft von der Decke",
            days_ago=0, unit_id="201",
        )

        result = detect_ghost_ticket(new_ticket, [old_ticket])
        assert result.riser_linked_ids is not None
        assert str(old_ticket.id) in result.riser_linked_ids

    def test_different_columns_not_riser_linked(self):
        """Tickets in different columns should NOT be riser-linked."""
        building = uuid.uuid4()

        # Unit 101 = pos 1; unit 202 = pos 2
        old_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasserschaden an der Decke",
            days_ago=30, unit_id="101",
        )
        new_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasser tropft von der Decke",
            days_ago=0, unit_id="202",
        )

        result = detect_ghost_ticket(new_ticket, [old_ticket])
        assert result.riser_linked_ids is None

    def test_same_unit_not_riser_linked(self):
        """Tickets in the SAME unit should not appear in riser_linked_ids."""
        building = uuid.uuid4()

        old_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasserschaden",
            days_ago=30, unit_id="101",
        )
        new_ticket = make_ticket(
            building, "MEP_PLUMBING", "Wasserschaden an der Decke",
            days_ago=0, unit_id="101",
        )

        result = detect_ghost_ticket(new_ticket, [old_ticket])
        # Same unit → won't be in riser_linked (riser requires DIFFERENT units)
        assert result.riser_linked_ids is None
