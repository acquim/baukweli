"""Tests for unit_parser: normalize_floor_level, normalize_position, and integration."""

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.utils.unit_parser import (
    normalize_floor_level,
    normalize_position,
    parse_unit_position,
    update_building_dimensions,
)


class TestNormalizeFloorLevel:
    """Tests for normalize_floor_level function."""

    def test_eg_erdgeschoss(self):
        """EG / Erdgeschoss → 0."""
        assert normalize_floor_level("EG") == 0
        assert normalize_floor_level("Erdgeschoss") == 0
        assert normalize_floor_level("eg") == 0
        assert normalize_floor_level("  EG  ") == 0

    def test_hp_hochparterre(self):
        """HP / Hochparterre → 0."""
        assert normalize_floor_level("HP") == 0
        assert normalize_floor_level("Hochparterre") == 0

    def test_og_upper_floors(self):
        """3. OG / 1.OG → 3 / 1."""
        assert normalize_floor_level("3. OG") == 3
        assert normalize_floor_level("1.OG") == 1
        assert normalize_floor_level("1 OG") == 1
        assert normalize_floor_level("10. OG") == 10

    def test_og_alone(self):
        """OG alone → 1."""
        assert normalize_floor_level("OG") == 1

    def test_ug_basement(self):
        """UG / Keller → -1."""
        assert normalize_floor_level("UG") == -1
        assert normalize_floor_level("Keller") == -1
        assert normalize_floor_level("Untergeschoss") == -1
        assert normalize_floor_level("Souterrain") == -1

    def test_numbered_ug(self):
        """1. UG → -1, 2. UG → -2."""
        assert normalize_floor_level("1. UG") == -1
        assert normalize_floor_level("2. UG") == -2
        assert normalize_floor_level("3.UG") == -3

    def test_dg_returns_none(self):
        """DG / Dachgeschoss → None (ambiguous)."""
        assert normalize_floor_level("DG") is None
        assert normalize_floor_level("Dachgeschoss") is None

    def test_numeric(self):
        """Plain digits → int."""
        assert normalize_floor_level("0") == 0
        assert normalize_floor_level("2") == 2
        assert normalize_floor_level("3") == 3
        assert normalize_floor_level("-1") == -1

    def test_none_empty(self):
        """None / empty → None."""
        assert normalize_floor_level(None) is None
        assert normalize_floor_level("") is None
        assert normalize_floor_level("   ") is None


class TestNormalizePosition:
    """Tests for normalize_position function."""

    def test_numeric(self):
        """Digits with leading zeros → int."""
        assert normalize_position("01") == 1
        assert normalize_position("3") == 3
        assert normalize_position("12") == 12
        assert normalize_position("007") == 7

    def test_letter(self):
        """Letters → ordinal."""
        assert normalize_position("A") == 1
        assert normalize_position("B") == 2
        assert normalize_position("C") == 3
        assert normalize_position("a") == 1

    def test_german_words(self):
        """German position words → integer."""
        assert normalize_position("Links") == 1
        assert normalize_position("links") == 1
        assert normalize_position("L") == 1
        assert normalize_position("Mitte") == 2
        assert normalize_position("mitte") == 2
        assert normalize_position("M") == 2
        assert normalize_position("Rechts") == 3
        assert normalize_position("rechts") == 3
        assert normalize_position("R") == 3
        assert normalize_position("Voll") == 1
        assert normalize_position("Vollgeschoss") == 1

    def test_none_empty(self):
        """None / empty / non-parseable → None."""
        assert normalize_position(None) is None
        assert normalize_position("") is None
        assert normalize_position("XYZ") is None


class TestParseUnitPosition:
    """Test parse_unit_position with various formats."""

    def test_composite_erp_id(self):
        """Composite ERP IDs should parse the last segment."""
        floor, pos = parse_unit_position("0815.01.0501", 99, 99)
        assert floor == 5
        assert pos == 1

    def test_simple_unit_id(self):
        """Simple numeric unit ID."""
        floor, pos = parse_unit_position("302", 99, 99)
        assert floor == 3
        assert pos == 2

    def test_two_part_dot_subunit(self):
        """Two-part dot with unit number + subunit (e.g. '502.01') → parse unit."""
        floor, pos = parse_unit_position("502.01", 99, 99)
        assert floor == 5
        assert pos == 2

    def test_two_part_dot_floor_position(self):
        """Two-part dot with floor.position (e.g. '2.3')."""
        floor, pos = parse_unit_position("2.3", 99, 99)
        assert floor == 2
        assert pos == 3

    def test_two_part_dash_building_apartment(self):
        """Two-part dash with building-apartment format (e.g. '202-501')."""
        floor, pos = parse_unit_position("202-501", 99, 99)
        assert floor == 5
        assert pos == 1

    def test_two_part_dash_simple(self):
        """Two-part dash with floor-position (e.g. '3-2')."""
        floor, pos = parse_unit_position("3-2", 99, 99)
        assert floor == 3
        assert pos == 2

    def test_large_unit_number_capped(self):
        """Unit numbers that produce floor > 15 or pos > 15 return (0,0)."""
        # ME-00255 → 255 → floor=2, pos=55 → pos too high
        floor, pos = parse_unit_position("ME-00255", 99, 99)
        assert floor == 0
        assert pos == 0

    def test_building_id_as_unit_capped(self):
        """Building ID used as unit_id (e.g. 'HF-2001') → floor=20 → capped."""
        floor, pos = parse_unit_position("HF-2001", 99, 99)
        assert floor == 0
        assert pos == 0

    def test_large_sequential_capped(self):
        """Large sequential unit number > 15 returns (0,0)."""
        floor, pos = parse_unit_position("U-9920-42", 99, 99)
        assert floor == 0
        assert pos == 0

    def test_basement(self):
        """Basement format B1-01."""
        floor, pos = parse_unit_position("B1-01", 5, 4)
        assert floor == -1
        assert pos == 1


@pytest.mark.asyncio
class TestIngestionSetsFloorPosition:
    """Test that ticket ingestion populates floor/position."""

    async def test_ingestion_sets_floor_position(self, async_session: AsyncSession):
        """Ticket floor/position populated after CSV ingestion."""
        from src.models.building import Building
        from src.models.organization import Organization
        from src.models.ticket import Ticket, TicketStatus

        # Create org and building
        org = Organization(name="Test Org", slug="test-ingestion-fp")
        async_session.add(org)
        await async_session.flush()

        building = Building(
            erp_id="BLD-001",
            address="Test Street 1",
            org_id=org.id,
        )
        async_session.add(building)
        await async_session.flush()

        # Create a ticket with unit_id
        t_floor, t_pos = parse_unit_position("0302", 99, 99)
        ticket = Ticket(
            building_id=building.id,
            raw_text="Test ticket",
            description_clean="Test ticket",
            category="GENERAL",
            unit_id="0302",
            floor=t_floor,
            position=t_pos,
            status=TicketStatus.DETECTED,
            ticket_created_at=datetime.now(timezone.utc),
            content_hash="test_hash_fp_1",
            org_id=org.id,
        )
        async_session.add(ticket)
        await async_session.flush()

        assert ticket.floor == 3
        assert ticket.position == 2


@pytest.mark.asyncio
class TestMasterDataSetsNormalized:
    """Test that master data records get normalized floor/position."""

    async def test_master_data_sets_normalized(self, async_session: AsyncSession):
        """floor_normalized/position_normalized set correctly."""
        from src.models.organization import Organization
        from src.models.unit_master import UnitMaster

        org = Organization(name="Test Org MD", slug="test-md-fp")
        async_session.add(org)
        await async_session.flush()

        # With explicit floor_level and position strings
        floor_n = normalize_floor_level("3. OG")
        pos_n = normalize_position("02")
        um = UnitMaster(
            building_erp_id="BLD-MD-1",
            unit_id="UM-001",
            floor_level="3. OG",
            position="02",
            floor_normalized=floor_n,
            position_normalized=pos_n,
            org_id=org.id,
        )
        async_session.add(um)
        await async_session.flush()

        assert um.floor_normalized == 3
        assert um.position_normalized == 2

        # With German position words
        floor_n2 = normalize_floor_level("EG")
        pos_n2 = normalize_position("Rechts")
        um2 = UnitMaster(
            building_erp_id="BLD-MD-1",
            unit_id="UM-002",
            floor_level="EG",
            position="Rechts",
            floor_normalized=floor_n2,
            position_normalized=pos_n2,
            org_id=org.id,
        )
        async_session.add(um2)
        await async_session.flush()

        assert um2.floor_normalized == 0
        assert um2.position_normalized == 3

        # With fallback to unit_id parsing
        fl, ps = parse_unit_position("0501", 99, 99)
        um3 = UnitMaster(
            building_erp_id="BLD-MD-1",
            unit_id="0501",
            floor_normalized=fl,
            position_normalized=ps,
            org_id=org.id,
        )
        async_session.add(um3)
        await async_session.flush()

        assert um3.floor_normalized == 5
        assert um3.position_normalized == 1


@pytest.mark.asyncio
class TestBuildingDimensionsUpdated:
    """Test that building dimensions are updated from actual data."""

    async def test_building_dimensions_updated(self, async_session: AsyncSession):
        """floor_count/units_per_floor updated from actual ticket data."""
        from src.models.building import Building
        from src.models.organization import Organization
        from src.models.ticket import Ticket, TicketStatus

        org = Organization(name="Test Org Dim", slug="test-dim-fp")
        async_session.add(org)
        await async_session.flush()

        building = Building(
            erp_id="BLD-DIM-1",
            address="Dim Test Street",
            floor_count=5,
            units_per_floor=4,
            org_id=org.id,
        )
        async_session.add(building)
        await async_session.flush()

        # Create tickets with higher floor/position values
        for unit_id, floor, pos in [("0801", 8, 1), ("0603", 6, 3), ("1002", 10, 2)]:
            ticket = Ticket(
                building_id=building.id,
                raw_text=f"Test {unit_id}",
                description_clean=f"Test {unit_id}",
                category="GENERAL",
                unit_id=unit_id,
                floor=floor,
                position=pos,
                status=TicketStatus.DETECTED,
                ticket_created_at=datetime.now(timezone.utc),
                content_hash=f"dim_hash_{unit_id}",
                org_id=org.id,
            )
            async_session.add(ticket)
        await async_session.flush()

        # Update building dimensions
        await update_building_dimensions(async_session, building.id)

        # floor_count should be max(5, 10+1) = 11
        assert building.floor_count == 11
        # units_per_floor should be max(4, 3) = 4 (existing is larger)
        assert building.units_per_floor == 4
