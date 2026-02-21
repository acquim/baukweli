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
    """Without explicit auth header, dev mode auto-provisions a user (200)."""
    response = await client.post(
        "/api/v1/notifications/push-token",
        json={"token": "ExponentPushToken[abc123xyz]"},
    )
    # auth_enabled=False in tests → dev user is auto-provisioned, so 200
    assert response.status_code == 200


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
