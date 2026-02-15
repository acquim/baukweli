"""Tests for the Expo push notification service."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from src.services.push_notification import send_push_notification


@pytest.mark.asyncio
async def test_send_push_notification_success():
    """Successful push sends correct payload to Expo API."""
    mock_response = AsyncMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"data": {"status": "ok"}}
    mock_response.raise_for_status = AsyncMock()

    with patch("src.services.push_notification.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await send_push_notification(
            to="ExponentPushToken[abc123]",
            title="New Task",
            body="Please check unit 3A",
            data={"type": "task_dispatch", "task_id": "123"},
        )

        assert result is not None
        mock_client.post.assert_called_once()
        call_kwargs = mock_client.post.call_args
        payload = call_kwargs.kwargs["json"] if "json" in call_kwargs.kwargs else call_kwargs[1]["json"]
        assert payload["to"] == "ExponentPushToken[abc123]"
        assert payload["title"] == "New Task"
        assert payload["body"] == "Please check unit 3A"
        assert payload["data"]["type"] == "task_dispatch"
        assert payload["sound"] == "default"


@pytest.mark.asyncio
async def test_send_push_notification_empty_token():
    """Empty token returns None without making HTTP call."""
    result = await send_push_notification(to="", title="Test", body="Body")
    assert result is None


@pytest.mark.asyncio
async def test_send_push_notification_invalid_token():
    """Non-Expo token format returns None without making HTTP call."""
    result = await send_push_notification(
        to="not-a-valid-token", title="Test", body="Body"
    )
    assert result is None


@pytest.mark.asyncio
async def test_send_push_notification_none_token():
    """None token returns None without making HTTP call."""
    result = await send_push_notification(to=None, title="Test", body="Body")  # type: ignore[arg-type]
    assert result is None


@pytest.mark.asyncio
async def test_send_push_notification_http_error():
    """HTTP error returns None (no raise)."""
    with patch("src.services.push_notification.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.HTTPStatusError(
            "500", request=httpx.Request("POST", "https://example.com"), response=httpx.Response(500)
        )
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await send_push_notification(
            to="ExponentPushToken[abc123]",
            title="Test",
            body="Body",
        )
        assert result is None


@pytest.mark.asyncio
async def test_send_push_notification_connection_error():
    """Connection error returns None (no raise)."""
    with patch("src.services.push_notification.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.ConnectError("Connection refused")
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await send_push_notification(
            to="ExponentPushToken[abc123]",
            title="Test",
            body="Body",
        )
        assert result is None
