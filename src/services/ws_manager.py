"""In-memory WebSocket connection manager.

Tracks active connections per user_id. Thread-safe within
a single asyncio event loop (FastAPI's default).
"""

import logging
import uuid
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

_log = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections keyed by user_id.

    A user may have multiple active connections (e.g. multiple devices).
    Dead connections are automatically pruned on send failure.
    """

    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)
        _log.info("WS connected: user=%s (total=%d)", user_id, self.count())

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        self._connections[user_id].discard(websocket)
        if not self._connections[user_id]:
            self._connections.pop(user_id, None)
        _log.info("WS disconnected: user=%s (total=%d)", user_id, self.count())

    async def send_to_user(self, user_id: uuid.UUID, event: dict[str, Any]) -> None:
        """Send a JSON event to all connections for a given user."""
        connections = self._connections.get(user_id)
        if not connections:
            return
        dead: list[WebSocket] = []
        for ws in connections:
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            connections.discard(ws)
        if user_id in self._connections and not self._connections[user_id]:
            del self._connections[user_id]

    def count(self) -> int:
        return sum(len(conns) for conns in self._connections.values())

    def is_connected(self, user_id: uuid.UUID) -> bool:
        return bool(self._connections.get(user_id))


# Module-level singleton
ws_manager = ConnectionManager()
