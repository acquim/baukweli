"""JWT verification, JWKS key management, and Auth0 API helpers."""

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


# --- Cached Auth0 API helpers ---
# These avoid hitting Auth0's API on every single request.

# Per-user role cache: {user_id: (roles, fetched_at)}
_user_roles_cache: dict[str, tuple[list[str], float]] = {}
_ROLES_CACHE_TTL = 300  # 5 minutes

# Per-token userinfo cache: {token_hash: (userinfo, fetched_at)}
_userinfo_cache: dict[str, tuple[dict[str, Any], float]] = {}
_USERINFO_CACHE_TTL = 300  # 5 minutes


async def fetch_userinfo(access_token: str) -> dict[str, Any]:
    """Fetch user profile from Auth0's /userinfo endpoint (cached 5 min).

    Used as a fallback when the JWT doesn't contain email/name claims
    (i.e. the Auth0 Post Login Action hasn't been deployed yet).
    """
    now = time.time()
    # Use last 16 chars of token as cache key (avoids storing full token)
    cache_key = access_token[-16:]
    cached = _userinfo_cache.get(cache_key)
    if cached and (now - cached[1]) < _USERINFO_CACHE_TTL:
        return cached[0]

    settings = get_settings()
    url = f"https://{settings.auth0_domain}/userinfo"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, headers={"Authorization": f"Bearer {access_token}"})
        resp.raise_for_status()
        userinfo = resp.json()

    _userinfo_cache[cache_key] = (userinfo, now)
    return userinfo


# Module-level cache for M2M token
_m2m_token: str | None = None
_m2m_token_expires_at: float = 0


async def get_m2m_token() -> str | None:
    """Get a cached Machine-to-Machine token for Auth0 Management API."""
    global _m2m_token, _m2m_token_expires_at

    settings = get_settings()
    if not settings.auth0_client_secret:
        return None

    now = time.time()
    if _m2m_token and now < _m2m_token_expires_at - 60:
        return _m2m_token

    url = f"https://{settings.auth0_domain}/oauth/token"
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json={
            "client_id": settings.auth0_client_id,
            "client_secret": settings.auth0_client_secret,
            "audience": f"https://{settings.auth0_domain}/api/v2/",
            "grant_type": "client_credentials",
        })
        resp.raise_for_status()
        data = resp.json()
        _m2m_token = data["access_token"]
        _m2m_token_expires_at = now + data.get("expires_in", 86400)
        return _m2m_token


# Backward-compat alias
_get_m2m_token = get_m2m_token


async def fetch_user_roles(user_id: str) -> list[str]:
    """Fetch user's Auth0 roles via the Management API (cached 5 min per user).

    Returns a list of role names (lowercased).
    """
    now = time.time()
    cached = _user_roles_cache.get(user_id)
    if cached and (now - cached[1]) < _ROLES_CACHE_TTL:
        return cached[0]

    token = await get_m2m_token()
    if not token:
        return []

    settings = get_settings()
    url = f"https://{settings.auth0_domain}/api/v2/users/{user_id}/roles"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code != 200:
            return []
        roles = resp.json()
        result = [r["name"].lower() for r in roles if "name" in r]

    _user_roles_cache[user_id] = (result, now)
    return result


def reset_jwks_client() -> None:
    """Reset the cached JWKS client (for testing)."""
    global _jwks_client, _jwks_client_created_at
    _jwks_client = None
    _jwks_client_created_at = 0
