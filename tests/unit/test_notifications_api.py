"""Tests for push notification token registration endpoint."""

import pytest


@pytest.mark.asyncio
async def test_register_push_token(auth_client):
    """Authenticated user can register an Expo push token."""
    response = await auth_client.post(
        "/api/v1/notifications/push-token",
        json={"token": "ExponentPushToken[abc123xyz]"},
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_register_push_token_unauthenticated(client):
    """Unauthenticated request returns 401 or 403."""
    response = await client.post(
        "/api/v1/notifications/push-token",
        json={"token": "ExponentPushToken[abc123xyz]"},
    )
    # Without auth, the endpoint should reject (401 or 403 depending on auth setup)
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_register_push_token_stored_on_user(auth_client, async_session, test_user):
    """Token is persisted on the user record."""
    token = "ExponentPushToken[stored_test_token]"
    response = await auth_client.post(
        "/api/v1/notifications/push-token",
        json={"token": token},
    )
    assert response.status_code == 200

    # Refresh user from DB
    await async_session.refresh(test_user)
    assert test_user.expo_push_token == token


@pytest.mark.asyncio
async def test_register_push_token_missing_body(auth_client):
    """Missing token field returns 422."""
    response = await auth_client.post(
        "/api/v1/notifications/push-token",
        json={},
    )
    assert response.status_code == 422
