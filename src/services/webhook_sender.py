"""Fire-and-forget webhook sender with HMAC-SHA256 signing."""

import hashlib
import hmac
import json
import logging
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


async def send_webhook(url: str, secret: str, event: str, payload: dict) -> bool:
    """POST JSON payload with X-Baukweli-Signature (HMAC-SHA256). Fire-and-forget."""
    try:
        body = json.dumps({
            "event": event,
            "timestamp": datetime.utcnow().isoformat(),
            "data": payload,
        })

        signature = hmac.new(
            secret.encode("utf-8"),
            body.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Baukweli-Event": event,
                    "X-Baukweli-Signature": f"sha256={signature}",
                },
            )
            resp.raise_for_status()

        logger.info("Webhook sent: %s → %s (status %d)", event, url, resp.status_code)
        return True
    except Exception:
        logger.exception("Failed to send webhook: %s → %s", event, url)
        return False
