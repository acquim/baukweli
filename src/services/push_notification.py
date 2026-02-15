"""Fire-and-forget Expo push notification sender."""

import logging
from typing import Any

import httpx

_log = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


async def send_push_notification(
    to: str,
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Send an Expo push notification.

    Fire-and-forget: catches all exceptions internally, logs warnings but
    never raises so task creation is never blocked.

    Returns the Expo response data on success, None on failure.
    """
    if not to or not to.startswith("ExponentPushToken["):
        _log.warning("Invalid or missing Expo push token: %s", to)
        return None

    payload = {
        "to": to,
        "title": title,
        "body": body,
        "sound": "default",
        "priority": "high",
    }
    if data:
        payload["data"] = data

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                EXPO_PUSH_URL,
                json=payload,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )
            response.raise_for_status()
            result = response.json()
            _log.info("Push notification sent to %s", to[:30])
            return result
    except Exception:
        _log.warning("Failed to send push notification to %s", to[:30], exc_info=True)
        return None
