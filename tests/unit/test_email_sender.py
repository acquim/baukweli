"""Tests for email sender service."""

from unittest.mock import AsyncMock, patch

import pytest

from src.services.email_sender import (
    _build_html,
    send_email,
    send_vendor_status_email,
)


def test_build_html_probation():
    html = _build_html("Acme GmbH", "probation", "High ghost rate", "Test Org")
    assert "Acme GmbH" in html
    assert "probation" in html
    assert "High ghost rate" in html
    assert "Test Org" in html


def test_build_html_blocked_with_categories():
    html = _build_html(
        "Acme GmbH", "blocked", "Repeated failures", "Test Org",
        blocked_categories=["LEGAL_MOLD", "SAFETY_FIRE"],
    )
    assert "suspended" in html
    assert "LEGAL_MOLD" in html
    assert "SAFETY_FIRE" in html


def test_build_html_active_restore():
    html = _build_html("Acme GmbH", "active", "Improved", "Test Org")
    assert "restored" in html
    assert "active status" in html


@pytest.mark.asyncio
async def test_send_email_disabled():
    """When SMTP is disabled, send_email returns False immediately."""
    with patch("src.services.email_sender.get_settings") as mock_settings:
        mock_settings.return_value.smtp_enabled = False
        result = await send_email("test@example.com", "Subject", "<p>Body</p>")
        assert result is False


@pytest.mark.asyncio
async def test_send_email_success():
    """When SMTP is enabled and send succeeds, returns True."""
    with patch("src.services.email_sender.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.smtp_enabled = True
        settings.smtp_host = "smtp.example.com"
        settings.smtp_port = 587
        settings.smtp_user = "user"
        settings.smtp_password = "pass"
        settings.smtp_from_email = "noreply@test.com"
        settings.smtp_from_name = "Test"

        with patch("aiosmtplib.send", new_callable=AsyncMock) as mock_send:
            result = await send_email("to@example.com", "Subject", "<p>Body</p>")
            assert result is True
            mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_send_email_exception_returns_false():
    """When SMTP send raises, returns False without propagating."""
    with patch("src.services.email_sender.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.smtp_enabled = True
        settings.smtp_host = "smtp.example.com"
        settings.smtp_port = 587
        settings.smtp_user = "user"
        settings.smtp_password = "pass"
        settings.smtp_from_email = "noreply@test.com"
        settings.smtp_from_name = "Test"

        with patch("aiosmtplib.send", new_callable=AsyncMock, side_effect=Exception("SMTP down")):
            result = await send_email("to@example.com", "Subject", "<p>Body</p>")
            assert result is False


@pytest.mark.asyncio
async def test_send_vendor_status_email():
    """send_vendor_status_email composes correct subject and calls send_email."""
    with patch("src.services.email_sender.send_email", new_callable=AsyncMock, return_value=True) as mock:
        result = await send_vendor_status_email(
            vendor_name="Acme GmbH",
            vendor_email="acme@vendor.de",
            new_status="blocked",
            reason="Too many ghost tickets",
            org_name="Test Property Mgmt",
            blocked_categories=["LEGAL_MOLD"],
        )
        assert result is True
        mock.assert_called_once()
        args = mock.call_args
        assert "acme@vendor.de" == args[0][0]
        assert "Suspension Notice" in args[0][1]
        assert "LEGAL_MOLD" in args[0][2]
