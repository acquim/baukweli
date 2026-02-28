"""Application configuration using Pydantic settings."""

from functools import lru_cache

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql+asyncpg://hmi_user:hmi_password@localhost:5432/hmi_db"
    database_url_sync: str = "postgresql://hmi_user:hmi_password@localhost:5432/hmi_db"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = False

    # NLP
    spacy_model: str = "de_core_news_sm"
    ghost_detection_window_days: int = 90
    ghost_similarity_threshold: float = 0.85

    # Auth0
    auth0_domain: str = ""
    auth0_audience: str = ""
    auth0_client_id: str = ""
    auth0_client_secret: str = ""
    auth0_claim_namespace: str = ""  # e.g. "https://myapp.com/" — derived from auth0_domain if empty
    auth0_webhook_secret: str = ""  # Bearer token for Auth0 Log Streaming webhook
    auth_enabled: bool = True

    # SCIM
    scim_base_url: str = "http://localhost:8000"

    # CORS
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5176",
        "http://localhost:8081",
        "http://localhost:8082",
    ]

    # File uploads
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 10

    # Audit vault
    audit_vault_backend: str = "local"
    audit_vault_dir: str = "vault"
    audit_vault_retention_days: int = 30

    # Email (SMTP)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@baukweli.com"
    smtp_from_name: str = "Baukweli"
    smtp_enabled: bool = False

    # Sentinel
    sentinel_check_interval_hours: int = 6  # 0 = disabled

    # SLA
    sla_check_interval_hours: int = 1  # 0 = disabled

    # Digest
    digest_check_interval_hours: int = 1  # 0 = disabled

    # User sync (Auth0 → DB)
    user_sync_interval_hours: int = 6  # 0 = disabled

    # S3 (optional, for audit vault)
    s3_bucket_name: str = ""
    s3_region: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_endpoint_url: str = ""


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
