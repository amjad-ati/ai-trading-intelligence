"""WebSocket للتحديثات اللحظية — يبث أحداث الدورة والتنفيذ للمستخدم صاحبها فقط."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ...security import decode_token

router = APIRouter()


class ConnectionManager:
    def __init__(self) -> None:
        self.active: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self.active.setdefault(user_id, set()).add(ws)

    async def disconnect(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self.active.get(user_id, set()).discard(ws)

    async def broadcast(self, user_id: str, event: dict) -> None:
        for ws in list(self.active.get(user_id, set())):
            try:
                await ws.send_text(json.dumps(event, ensure_ascii=False))
            except Exception:  # pragma: no cover - عميل مفصول
                await self.disconnect(user_id, ws)


manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, token: str | None = None):
    if not token:
        await ws.close(code=4401)
        return
    try:
        payload = decode_token(token)
    except Exception:
        await ws.close(code=4401)
        return
    user_id = payload.get("sub")
    await manager.connect(user_id, ws)
    try:
        await ws.send_text(json.dumps({"type": "connected", "user_id": user_id}, ensure_ascii=False))
        while True:
            # نستقبل رسائل keep-alive فقط
            await ws.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(user_id, ws)
