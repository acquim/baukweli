"""Unit tests for WebSocket ConnectionManager."""

import uuid
from unittest.mock import AsyncMock

import pytest

from src.services.ws_manager import ConnectionManager


@pytest.fixture
def manager():
    return ConnectionManager()


def _make_ws():
    """Create a mock WebSocket."""
    ws = AsyncMock()
    ws.send_json = AsyncMock()
    ws.accept = AsyncMock()
    return ws


@pytest.mark.asyncio
async def test_connect_and_count(manager):
    user_id = uuid.uuid4()
    ws = _make_ws()
    await manager.connect(user_id, ws)
    assert manager.count() == 1
    assert manager.is_connected(user_id)
    ws.accept.assert_awaited_once()


@pytest.mark.asyncio
async def test_disconnect(manager):
    user_id = uuid.uuid4()
    ws = _make_ws()
    await manager.connect(user_id, ws)
    manager.disconnect(user_id, ws)
    assert manager.count() == 0
    assert not manager.is_connected(user_id)


@pytest.mark.asyncio
async def test_send_to_user(manager):
    user_id = uuid.uuid4()
    ws = _make_ws()
    await manager.connect(user_id, ws)

    event = {"type": "task_dispatched", "payload": {"task_id": "abc"}}
    await manager.send_to_user(user_id, event)

    ws.send_json.assert_awaited_once_with(event)


@pytest.mark.asyncio
async def test_send_to_user_multiple_connections(manager):
    user_id = uuid.uuid4()
    ws1 = _make_ws()
    ws2 = _make_ws()
    await manager.connect(user_id, ws1)
    await manager.connect(user_id, ws2)
    assert manager.count() == 2

    event = {"type": "task_dispatched", "payload": {}}
    await manager.send_to_user(user_id, event)

    ws1.send_json.assert_awaited_once_with(event)
    ws2.send_json.assert_awaited_once_with(event)


@pytest.mark.asyncio
async def test_send_prunes_dead_connections(manager):
    user_id = uuid.uuid4()
    ws_good = _make_ws()
    ws_dead = _make_ws()
    ws_dead.send_json.side_effect = Exception("Connection lost")

    await manager.connect(user_id, ws_good)
    await manager.connect(user_id, ws_dead)
    assert manager.count() == 2

    await manager.send_to_user(user_id, {"type": "test", "payload": {}})

    # Dead connection should have been pruned
    assert manager.count() == 1
    assert manager.is_connected(user_id)


@pytest.mark.asyncio
async def test_send_to_nonexistent_user(manager):
    """Should not raise when sending to a user with no connections."""
    await manager.send_to_user(uuid.uuid4(), {"type": "test", "payload": {}})


@pytest.mark.asyncio
async def test_disconnect_idempotent(manager):
    user_id = uuid.uuid4()
    ws = _make_ws()
    await manager.connect(user_id, ws)
    manager.disconnect(user_id, ws)
    # Second disconnect should not raise
    manager.disconnect(user_id, ws)
    assert manager.count() == 0


@pytest.mark.asyncio
async def test_all_dead_connections_cleanup(manager):
    """When all connections for a user die, the user entry is removed."""
    user_id = uuid.uuid4()
    ws_dead = _make_ws()
    ws_dead.send_json.side_effect = Exception("Connection lost")

    await manager.connect(user_id, ws_dead)
    assert manager.is_connected(user_id)

    await manager.send_to_user(user_id, {"type": "test", "payload": {}})

    assert not manager.is_connected(user_id)
    assert manager.count() == 0


@pytest.mark.asyncio
async def test_multiple_users(manager):
    uid1 = uuid.uuid4()
    uid2 = uuid.uuid4()
    ws1 = _make_ws()
    ws2 = _make_ws()
    await manager.connect(uid1, ws1)
    await manager.connect(uid2, ws2)
    assert manager.count() == 2

    event = {"type": "task_dispatched", "payload": {"task_id": "123"}}
    await manager.send_to_user(uid1, event)

    ws1.send_json.assert_awaited_once_with(event)
    ws2.send_json.assert_not_awaited()
