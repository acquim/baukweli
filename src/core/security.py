"""JWT verification and JWKS key management for Auth0."""

import time
from typing import Any

import httpx
import jwt
from jwt import PyJWKClient

from src.config import get_settings

# Module-level cache for JWKS client
_jwks_client: PyJWKClient | None = None
_jwks_client_created_at: float = 0
_JWKS_TTL_SECONDS = 3600  # 1 hour


def _get_jwks_client() -> PyJWKClient:
    """Get or create a cached JWKS client."""
    global _jwks_client, _jwks_client_created_at

    settings = get_settings()
    now = time.time()

    if _jwks_client is None or (now - _jwks_client_created_at) > _JWKS_TTL_SECONDS:
        jwks_url = f"https://{settings.auth0_domain}/.well-known/jwks.json"
        _jwks_client = PyJWKClient(jwks_url, cache_keys=True)
        _jwks_client_created_at = now

    return _jwks_client


def verify_token(token: str) -> dict[str, Any]:
    """Verify and decode an Auth0 JWT token.

    Returns the decoded token payload.
    Raises jwt.exceptions.PyJWTError on any verification failure.
    """
    settings = get_settings()

    jwks_client = _get_jwks_client()
    signing_key = jwks_client.get_signing_key_from_jwt(token)

    payload = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        audience=settings.auth0_audience,
        issuer=f"https://{settings.auth0_domain}/",
    )

    return payload


def reset_jwks_client() -> None:
    """Reset the cached JWKS client (for testing)."""
    global _jwks_client, _jwks_client_created_at
    _jwks_client = None
    _jwks_client_created_at = 0
