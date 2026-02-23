"""Tests for file upload handler."""

import os
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from src.services.file_upload.handler import FileUploadHandler


class TestFileUploadHandler:
    """Tests for FileUploadHandler."""

    @pytest.fixture
    def temp_upload_dir(self):
        """Create a temporary upload directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def handler(self, temp_upload_dir):
        """Create a handler with temp directory."""
        with patch("src.services.file_upload.handler.get_settings") as mock_settings:
            mock_settings.return_value.upload_dir = temp_upload_dir
            mock_settings.return_value.max_upload_size_mb = 10
            handler = FileUploadHandler()
            handler.upload_dir = Path(temp_upload_dir)
            return handler

    @pytest.mark.asyncio
    async def test_save_file_creates_directory(self, handler):
        """Test that save_file creates necessary directories."""
        inspection_id = uuid.uuid4()
        content = b"fake image content"

        url, sha256_hex = await handler.save_file(
            file_content=content,
            filename="test.jpg",
            content_type="image/jpeg",
            inspection_id=inspection_id,
        )

        assert url.startswith("/uploads/inspections/")
        assert str(inspection_id) in url
        assert len(sha256_hex) == 64  # SHA-256 hex digest is 64 chars

    @pytest.mark.asyncio
    async def test_save_file_writes_content(self, handler):
        """Test that file content is actually written."""
        import hashlib

        inspection_id = uuid.uuid4()
        content = b"fake image content xyz"

        url, sha256_hex = await handler.save_file(
            file_content=content,
            filename="test.jpg",
            content_type="image/jpeg",
            inspection_id=inspection_id,
        )

        # Get the actual file path
        file_path = handler.get_file_path(url)
        assert file_path is not None
        assert file_path.exists()

        with open(file_path, "rb") as f:
            assert f.read() == content

        # Verify SHA-256 hash matches
        expected_hash = hashlib.sha256(content).hexdigest()
        assert sha256_hex == expected_hash

    @pytest.mark.asyncio
    async def test_invalid_content_type_raises(self, handler):
        """Test that invalid content type raises ValueError."""
        with pytest.raises(ValueError, match="Content type"):
            await handler.save_file(
                file_content=b"content",
                filename="test.txt",
                content_type="text/plain",
                inspection_id=uuid.uuid4(),
            )

    @pytest.mark.asyncio
    async def test_invalid_extension_raises(self, handler):
        """Test that invalid extension raises ValueError."""
        with pytest.raises(ValueError, match="extension"):
            await handler.save_file(
                file_content=b"content",
                filename="test.exe",
                content_type="image/jpeg",
                inspection_id=uuid.uuid4(),
            )

    @pytest.mark.asyncio
    async def test_file_too_large_raises(self, handler):
        """Test that oversized file raises ValueError."""
        handler.max_size_bytes = 100  # Set small limit

        with pytest.raises(ValueError, match="size exceeds"):
            await handler.save_file(
                file_content=b"x" * 200,
                filename="test.jpg",
                content_type="image/jpeg",
                inspection_id=uuid.uuid4(),
            )

    @pytest.mark.asyncio
    async def test_save_multiple_files(self, handler):
        """Test saving multiple files."""
        inspection_id = uuid.uuid4()
        files = [
            (b"content1", "photo1.jpg", "image/jpeg"),
            (b"content2", "photo2.png", "image/png"),
        ]

        results = await handler.save_files(files, inspection_id)

        assert len(results) == 2
        for url, sha256_hex in results:
            assert handler.get_file_path(url) is not None
            assert len(sha256_hex) == 64

    def test_delete_file(self, handler, temp_upload_dir):
        """Test file deletion."""
        # Create a test file
        test_dir = Path(temp_upload_dir) / "test"
        test_dir.mkdir(parents=True)
        test_file = test_dir / "test.jpg"
        test_file.write_bytes(b"content")

        # Delete it
        result = handler.delete_file("/uploads/test/test.jpg")
        assert result is True
        assert not test_file.exists()

    def test_delete_nonexistent_file(self, handler):
        """Test deleting non-existent file returns False."""
        result = handler.delete_file("/uploads/nonexistent.jpg")
        assert result is False

    def test_get_file_path_existing(self, handler, temp_upload_dir):
        """Test getting path for existing file."""
        # Create a test file
        test_dir = Path(temp_upload_dir) / "inspections" / "test"
        test_dir.mkdir(parents=True)
        test_file = test_dir / "test.jpg"
        test_file.write_bytes(b"content")

        path = handler.get_file_path("/uploads/inspections/test/test.jpg")
        assert path is not None
        assert path == test_file

    def test_get_file_path_nonexistent(self, handler):
        """Test getting path for non-existent file returns None."""
        path = handler.get_file_path("/uploads/nonexistent.jpg")
        assert path is None
