"""Tests for webhook sender service."""

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

import pytest

from src.services.webhook_sender import send_webhook


@pytest.mark.asyncio
async def test_send_webhook_success():
    """Webhook is sent successfully with HMAC signature."""
    with patch("src.services.webhook_sender.httpx.AsyncClient") as MockClient:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = lambda: None

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        result = await send_webhook(
            url="https://hooks.example.com/test",
            secret="test_secret",
            event="vendor_status_changed",
            payload={"vendor": "Acme"},
        )

        assert result is True
        mock_client_instance.post.assert_called_once()

        # Verify HMAC signature was included
        call_kwargs = mock_client_instance.post.call_args
        headers = call_kwargs.kwargs["headers"]
        assert "X-Baukweli-Signature" in headers
        assert headers["X-Baukweli-Signature"].startswith("sha256=")
        assert headers["X-Baukweli-Event"] == "vendor_status_changed"

        # Verify signature is correct
        body = call_kwargs.kwargs["content"]
        expected_sig = hmac.new(
            b"test_secret", body.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert headers["X-Baukweli-Signature"] == f"sha256={expected_sig}"


@pytest.mark.asyncio
async def test_send_webhook_failure_returns_false():
    """Webhook failure returns False without propagating."""
    with patch("src.services.webhook_sender.httpx.AsyncClient") as MockClient:
        mock_client_instance = AsyncMock()
        mock_client_instance.post.side_effect = Exception("Connection refused")
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        result = await send_webhook(
            url="https://hooks.example.com/test",
            secret="s",
            event="test",
            payload={},
        )
        assert result is False


@pytest.mark.asyncio
async def test_send_webhook_payload_structure():
    """Webhook payload contains event, timestamp, and data."""
    captured_body = None

    with patch("src.services.webhook_sender.httpx.AsyncClient") as MockClient:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = lambda: None

        mock_client_instance = AsyncMock()

        async def capture_post(url, content, headers):
            nonlocal captured_body
            captured_body = content
            return mock_response

        mock_client_instance.post = capture_post
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        await send_webhook(
            url="https://hooks.example.com/test",
            secret="secret",
            event="sentinel_alerts",
            payload={"alerts": [{"vendor": "Bad Corp"}]},
        )

        assert captured_body is not None
        parsed = json.loads(captured_body)
        assert parsed["event"] == "sentinel_alerts"
        assert "timestamp" in parsed
        assert parsed["data"]["alerts"][0]["vendor"] == "Bad Corp"
