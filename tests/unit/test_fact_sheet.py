"""Tests for evidence vault fact sheet generation."""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.services.audit_vault.fact_sheet import (
    build_fact_sheet,
    generate_and_store_fact_sheet,
    _extract_moisture_readings,
)


@pytest.fixture
def sample_ticket():
    """Create a sample ticket-like object for fact sheet tests."""
    return SimpleNamespace(
        id=uuid.UUID("00000000-0000-4000-a000-000000000050"),
        building_id=uuid.UUID("00000000-0000-4000-a000-000000000051"),
        category="LEGAL_MOLD",
        unit_id="WE03",
        is_ghost=True,
        ghost_related_ids=["00000000-0000-4000-a000-000000000052"],
        description_clean="Schimmelbildung im Schlafzimmer",
        status=SimpleNamespace(value="inspected"),
    )


@pytest.fixture
def sample_inspection():
    """Create a sample inspection-like object for fact sheet tests."""
    return SimpleNamespace(
        id=uuid.UUID("00000000-0000-4000-a000-000000000060"),
        inspector_id=uuid.UUID("00000000-0000-4000-a000-000000000061"),
        created_at=datetime(2024, 6, 15, 10, 30, 0, tzinfo=timezone.utc),
        notes="Visible mold on north wall",
        photo_urls=["photo1.jpg", "photo2.jpg"],
        photo_hashes={
            "photo1.jpg": "abc123def456",
            "photo2.jpg": "789ghi012jkl",
        },
        metadata_={
            "moisture_scan": [
                {"zone": "north_wall", "value": 78},
                {"zone": "south_wall", "value": 42},
            ],
            "visual_inspection": "confirmed",
        },
    )


def test_build_fact_sheet_structure(sample_inspection, sample_ticket):
    """Fact sheet has correct JSON structure."""
    org_id = "00000000-0000-4000-a000-000000000099"
    sheet = build_fact_sheet(sample_inspection, sample_ticket, org_id)

    assert sheet["schema_version"] == "1.0"
    assert sheet["org_id"] == org_id

    # Inspection fields
    assert sheet["inspection"]["id"] == str(sample_inspection.id)
    assert sheet["inspection"]["photo_count"] == 2
    assert sheet["inspection"]["notes"] == "Visible mold on north wall"

    # Ticket fields
    assert sheet["ticket"]["category"] == "LEGAL_MOLD"
    assert sheet["ticket"]["is_ghost"] is True
    assert sheet["ticket"]["unit_id"] == "WE03"

    # Evidence
    assert sheet["evidence"]["moisture_count"] == 2
    assert len(sheet["evidence"]["moisture_readings"]) == 2

    # Evidence integrity
    integrity = sheet["evidence"]["evidence_integrity"]
    assert integrity is not None
    assert integrity["algorithm"] == "SHA-256"
    assert integrity["photo_hashes"]["photo1.jpg"] == "abc123def456"

    # Photo hashes in inspection section
    assert sheet["inspection"]["photo_hashes"]["photo2.jpg"] == "789ghi012jkl"


def test_extract_moisture_from_dict():
    """Moisture extraction works for dict values."""
    metadata = {"moisture_level": {"zone": "corner", "value": 85}}
    readings = _extract_moisture_readings(metadata)
    assert len(readings) == 1
    assert readings[0]["zone"] == "corner"
    assert readings[0]["value"] == 85


def test_extract_moisture_empty():
    """No moisture keys -> empty list."""
    assert _extract_moisture_readings({"visual": "ok"}) == []
    assert _extract_moisture_readings(None) == []


@pytest.mark.asyncio
async def test_generate_and_store_success(sample_inspection, sample_ticket):
    """Fact sheet is stored via vault backend."""
    mock_vault = AsyncMock()
    mock_vault.store.return_value = "org/2024-06-15/abc_fact_sheet.json"

    with patch(
        "src.services.audit_vault.fact_sheet.get_vault_backend",
        return_value=mock_vault,
    ):
        key = await generate_and_store_fact_sheet(
            sample_inspection, sample_ticket, "test-org-id"
        )

    assert key == "org/2024-06-15/abc_fact_sheet.json"
    mock_vault.store.assert_called_once()
    call_args = mock_vault.store.call_args
    assert call_args.kwargs["org_id"] == "test-org-id"
    assert "fact_sheet_" in call_args.kwargs["filename"]


@pytest.mark.asyncio
async def test_generate_and_store_vault_failure(sample_inspection, sample_ticket):
    """Vault failure raises (caller wraps in try/except)."""
    mock_vault = AsyncMock()
    mock_vault.store.side_effect = IOError("Disk full")

    with patch(
        "src.services.audit_vault.fact_sheet.get_vault_backend",
        return_value=mock_vault,
    ), pytest.raises(IOError):
        await generate_and_store_fact_sheet(
            sample_inspection, sample_ticket, "test-org-id"
        )
