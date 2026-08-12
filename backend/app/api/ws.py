from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.serializers import account_to_dict, order_to_dict, tick_to_dict
from app.deps import get_state

logger = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self._clients)
        stale: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            await self.disconnect(ws)


manager = ConnectionManager()
replay_manager = ConnectionManager()


def _market_payload(msg_type: str) -> dict[str, Any]:
    state = get_state()
    tick = state.engine.get_last_tick()
    return {
        "type": msg_type,
        "tick": tick_to_dict(tick) if tick else None,
        "account": account_to_dict(state.engine.get_account_state()),
        "open_orders": [order_to_dict(o) for o in state.engine.get_open_orders()],
    }


def _replay_payload(msg_type: str) -> dict[str, Any]:
    state = get_state()
    if state.replay is None:
        return {
            "type": msg_type,
            "active": False,
            "status": None,
            "tick": None,
            "account": None,
            "open_orders": [],
        }
    session = state.replay
    tick = session.engine.get_last_tick()
    return {
        "type": msg_type,
        "active": True,
        "status": session.status,
        "tick": tick_to_dict(tick) if tick else None,
        "account": account_to_dict(session.engine.get_account_state()),
        "open_orders": [order_to_dict(o) for o in session.engine.get_open_orders()],
    }


@router.websocket("/ws/market")
async def market_ws(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        await ws.send_json(_market_payload("snapshot"))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(ws)


@router.websocket("/ws/replay")
async def replay_ws(ws: WebSocket) -> None:
    await replay_manager.connect(ws)
    try:
        await ws.send_json(_replay_payload("snapshot"))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await replay_manager.disconnect(ws)


async def broadcast_tick_and_account() -> None:
    await manager.broadcast(_market_payload("update"))


async def broadcast_replay_update() -> None:
    await replay_manager.broadcast(_replay_payload("update"))
