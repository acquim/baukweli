"""File upload handler for inspection photos."""

import hashlib
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import aiofiles

from src.config import get_settings


class FileUploadHandler:
    """Handle file uploads for inspection photos."""

    ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
    ALLOWED_CONTENT_TYPES = {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/heic",
    }

    def __init__(self) -> None:
        settings = get_settings()
        self.upload_dir = Path(settings.upload_dir)
        self.max_size_bytes = settings.max_upload_size_mb * 1024 * 1024

    async def save_file(
        self,
        file_content: bytes,
        filename: str,
        content_type: str,
        inspection_id: uuid.UUID,
    ) -> tuple[str, str]:
        """
        Save an uploaded file and return its URL path and SHA-256 hash.

        Args:
            file_content: The file binary content
            filename: Original filename
            content_type: MIME type of the file
            inspection_id: Associated inspection UUID

        Returns:
            Tuple of (relative URL path, SHA-256 hex digest)

        Raises:
            ValueError: If file type is not allowed or file is too large
        """
        # Validate content type
        if content_type not in self.ALLOWED_CONTENT_TYPES:
            raise ValueError(
                f"Content type '{content_type}' not allowed. "
                f"Allowed types: {', '.join(self.ALLOWED_CONTENT_TYPES)}"
            )

        # Validate file extension
        ext = Path(filename).suffix.lower()
        if ext not in self.ALLOWED_EXTENSIONS:
            raise ValueError(
                f"File extension '{ext}' not allowed. "
                f"Allowed extensions: {', '.join(self.ALLOWED_EXTENSIONS)}"
            )

        # Validate file size
        if len(file_content) > self.max_size_bytes:
            raise ValueError(
                f"File size exceeds maximum of {self.max_size_bytes // (1024 * 1024)} MB"
            )

        # Create directory structure: uploads/inspections/{inspection_id}/{date}/
        date_str = datetime.now(UTC).strftime("%Y-%m-%d")
        target_dir = self.upload_dir / "inspections" / str(inspection_id) / date_str
        target_dir.mkdir(parents=True, exist_ok=True)

        # Generate unique filename
        unique_filename = f"{uuid.uuid4()}{ext}"
        file_path = target_dir / unique_filename

        # Compute SHA-256 hash before writing
        sha256_hex = hashlib.sha256(file_content).hexdigest()

        # Write file
        async with aiofiles.open(file_path, "wb") as f:
            await f.write(file_content)

        # Return relative URL path and hash
        url = f"/uploads/inspections/{inspection_id}/{date_str}/{unique_filename}"
        return url, sha256_hex

    async def save_files(
        self,
        files: list[tuple[bytes, str, str]],
        inspection_id: uuid.UUID,
    ) -> list[tuple[str, str]]:
        """
        Save multiple files for an inspection.

        Args:
            files: List of (content, filename, content_type) tuples
            inspection_id: Associated inspection UUID

        Returns:
            List of (URL path, SHA-256 hash) tuples
        """
        results = []
        for content, filename, content_type in files:
            result = await self.save_file(content, filename, content_type, inspection_id)
            results.append(result)
        return results

    def delete_file(self, url_path: str) -> bool:
        """
        Delete a file by its URL path.

        Args:
            url_path: Relative URL path (e.g., /uploads/inspections/...)

        Returns:
            True if file was deleted, False if not found
        """
        # Convert URL path to file system path
        # Remove leading /uploads/ to get relative path
        if url_path.startswith("/uploads/"):
            relative_path = url_path[9:]  # Remove "/uploads/"
        else:
            relative_path = url_path

        file_path = self.upload_dir / relative_path

        if file_path.exists():
            os.remove(file_path)
            return True
        return False

    def get_file_path(self, url_path: str) -> Path | None:
        """
        Get the file system path for a URL path.

        Args:
            url_path: Relative URL path

        Returns:
            Path object if file exists, None otherwise
        """
        if url_path.startswith("/uploads/"):
            relative_path = url_path[9:]
        else:
            relative_path = url_path

        file_path = self.upload_dir / relative_path

        if file_path.exists():
            return file_path
        return None
