"""Audit vault backends for storing original upload files."""

import os
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

import aiofiles


class VaultBackend(Protocol):
    """Protocol for audit vault storage backends."""

    async def store(
        self,
        file_bytes: bytes,
        org_id: str,
        filename: str,
    ) -> str:
        """Store a file and return the vault key."""
        ...

    async def retrieve(self, vault_key: str) -> bytes:
        """Retrieve a file by its vault key."""
        ...

    async def cleanup_expired(self) -> int:
        """Remove files older than retention period. Returns count deleted."""
        ...


class LocalFileVault:
    """Local filesystem vault backend using aiofiles."""

    def __init__(self, vault_dir: str = "vault", retention_days: int = 30):
        self.vault_dir = Path(vault_dir)
        self.retention_days = retention_days

    async def store(
        self,
        file_bytes: bytes,
        org_id: str,
        filename: str,
    ) -> str:
        """Store file at {vault_dir}/{org_id}/{date}/{uuid}_{filename}."""
        today = date.today().isoformat()
        file_id = uuid.uuid4().hex[:12]
        safe_filename = filename.replace("/", "_").replace("\\", "_")

        rel_path = f"{org_id}/{today}/{file_id}_{safe_filename}"
        full_path = self.vault_dir / rel_path

        full_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(full_path, "wb") as f:
            await f.write(file_bytes)

        return rel_path

    async def retrieve(self, vault_key: str) -> bytes:
        """Retrieve file by vault key (relative path)."""
        full_path = self.vault_dir / vault_key
        if not full_path.exists():
            raise FileNotFoundError(f"Vault file not found: {vault_key}")

        async with aiofiles.open(full_path, "rb") as f:
            return await f.read()

    async def cleanup_expired(self) -> int:
        """Remove files older than retention_days. Returns count of files deleted."""
        if not self.vault_dir.exists():
            return 0

        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        deleted = 0

        for org_dir in self.vault_dir.iterdir():
            if not org_dir.is_dir():
                continue
            for date_dir in org_dir.iterdir():
                if not date_dir.is_dir():
                    continue
                try:
                    dir_date = datetime.fromisoformat(date_dir.name).replace(
                        tzinfo=timezone.utc
                    )
                except ValueError:
                    continue

                if dir_date < cutoff:
                    for file_path in date_dir.iterdir():
                        file_path.unlink()
                        deleted += 1
                    # Remove empty date directory
                    try:
                        date_dir.rmdir()
                    except OSError:
                        pass

            # Remove empty org directory
            try:
                org_dir.rmdir()
            except OSError:
                pass

        return deleted


class S3Vault:
    """S3-based vault backend (requires aioboto3)."""

    def __init__(
        self,
        bucket_name: str,
        region: str = "",
        access_key_id: str = "",
        secret_access_key: str = "",
        endpoint_url: str | None = None,
    ):
        self.bucket_name = bucket_name
        self.region = region
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.endpoint_url = endpoint_url

    def _get_session_kwargs(self) -> dict:
        kwargs: dict = {}
        if self.region:
            kwargs["region_name"] = self.region
        if self.access_key_id:
            kwargs["aws_access_key_id"] = self.access_key_id
        if self.secret_access_key:
            kwargs["aws_secret_access_key"] = self.secret_access_key
        return kwargs

    async def store(
        self,
        file_bytes: bytes,
        org_id: str,
        filename: str,
    ) -> str:
        """Store file in S3 bucket."""
        import aioboto3

        today = date.today().isoformat()
        file_id = uuid.uuid4().hex[:12]
        safe_filename = filename.replace("/", "_").replace("\\", "_")
        key = f"{org_id}/{today}/{file_id}_{safe_filename}"

        session = aioboto3.Session(**self._get_session_kwargs())
        async with session.client("s3", endpoint_url=self.endpoint_url) as s3:
            await s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=file_bytes,
            )

        return key

    async def retrieve(self, vault_key: str) -> bytes:
        """Retrieve file from S3."""
        import aioboto3

        session = aioboto3.Session(**self._get_session_kwargs())
        async with session.client("s3", endpoint_url=self.endpoint_url) as s3:
            response = await s3.get_object(
                Bucket=self.bucket_name,
                Key=vault_key,
            )
            return await response["Body"].read()

    async def cleanup_expired(self) -> int:
        """S3 lifecycle policies should handle expiration. Returns 0."""
        # S3 lifecycle rules are the recommended approach for expiration.
        return 0
