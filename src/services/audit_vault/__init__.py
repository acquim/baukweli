"""Audit vault service for archiving original uploads."""

from src.services.audit_vault.backend import LocalFileVault, VaultBackend


def get_vault_backend() -> VaultBackend:
    """Factory function returning the configured vault backend."""
    from src.config import get_settings

    settings = get_settings()

    if settings.audit_vault_backend == "s3" and settings.s3_bucket_name:
        try:
            from src.services.audit_vault.backend import S3Vault

            return S3Vault(
                bucket_name=settings.s3_bucket_name,
                region=settings.s3_region,
                access_key_id=settings.s3_access_key_id,
                secret_access_key=settings.s3_secret_access_key,
                endpoint_url=settings.s3_endpoint_url or None,
            )
        except ImportError:
            # aioboto3 not installed, fall back to local
            pass

    return LocalFileVault(
        vault_dir=settings.audit_vault_dir,
        retention_days=settings.audit_vault_retention_days,
    )
