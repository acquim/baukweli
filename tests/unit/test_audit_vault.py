"""Tests for audit vault backend."""

import asyncio
import os
import tempfile
from datetime import date, timedelta

import pytest

from src.services.audit_vault.backend import LocalFileVault


@pytest.fixture
def vault_dir(tmp_path):
    """Create a temporary vault directory."""
    return str(tmp_path / "vault")


@pytest.fixture
def vault(vault_dir):
    """Create a LocalFileVault instance."""
    return LocalFileVault(vault_dir=vault_dir, retention_days=7)


class TestLocalFileVault:
    """Tests for LocalFileVault."""

    @pytest.mark.asyncio
    async def test_store_and_retrieve_roundtrip(self, vault):
        """Store a file and retrieve it — content matches."""
        content = b"test CSV content; with German chars \xc3\xa4\xc3\xb6\xc3\xbc"
        key = await vault.store(content, org_id="org-123", filename="test.csv")

        assert key.startswith("org-123/")
        assert "test.csv" in key

        retrieved = await vault.retrieve(key)
        assert retrieved == content

    @pytest.mark.asyncio
    async def test_vault_key_format(self, vault):
        """Vault key follows {org_id}/{date}/{uuid}_{filename} format."""
        key = await vault.store(b"data", org_id="org-456", filename="upload.csv")

        parts = key.split("/")
        assert parts[0] == "org-456"
        assert parts[1] == date.today().isoformat()
        assert parts[2].endswith("_upload.csv")

    @pytest.mark.asyncio
    async def test_retrieve_nonexistent_raises(self, vault):
        """Retrieving a nonexistent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            await vault.retrieve("org-999/2024-01-01/nonexistent_file.csv")

    @pytest.mark.asyncio
    async def test_cleanup_expired(self, vault, vault_dir):
        """Cleanup removes files older than retention period."""
        # Create an old directory structure manually
        old_date = (date.today() - timedelta(days=30)).isoformat()
        old_dir = os.path.join(vault_dir, "org-test", old_date)
        os.makedirs(old_dir, exist_ok=True)

        old_file = os.path.join(old_dir, "abc123_old.csv")
        with open(old_file, "wb") as f:
            f.write(b"old data")

        # Create a recent file
        key = await vault.store(b"new data", org_id="org-test", filename="new.csv")

        deleted = await vault.cleanup_expired()
        assert deleted == 1
        assert not os.path.exists(old_file)

    @pytest.mark.asyncio
    async def test_cleanup_keeps_recent(self, vault):
        """Cleanup does not remove files within retention period."""
        key = await vault.store(b"recent data", org_id="org-test", filename="recent.csv")

        deleted = await vault.cleanup_expired()
        assert deleted == 0

        # File should still be retrievable
        data = await vault.retrieve(key)
        assert data == b"recent data"

    @pytest.mark.asyncio
    async def test_filename_sanitization(self, vault):
        """Filenames with path separators are sanitized."""
        key = await vault.store(b"data", org_id="org-1", filename="../../evil.csv")
        assert "/.." not in key
        assert "evil.csv" in key

    @pytest.mark.asyncio
    async def test_cleanup_empty_vault(self, vault):
        """Cleanup on empty vault returns 0."""
        deleted = await vault.cleanup_expired()
        assert deleted == 0
