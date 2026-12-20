"""In-process realtime fan-out for messages.

One process, one registry. A message is delivered to every websocket a participant
has open on this instance; nothing here decides who may read a conversation, that
already happened in `app.services.messaging`.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections import defaultdict

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[user_id].add(websocket)

    async def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._connections.get(user_id)
            if sockets is not None:
                sockets.discard(websocket)
                if not sockets:
                    self._connections.pop(user_id, None)

    def online(self, user_id: uuid.UUID) -> bool:
        return bool(self._connections.get(user_id))

    async def send_to(self, user_id: uuid.UUID, payload: dict) -> int:
        """Send to every socket of one user; drop sockets that are already gone."""
        data = json.dumps(payload, default=str)
        delivered = 0
        for websocket in list(self._connections.get(user_id, set())):
            try:
                await websocket.send_text(data)
                delivered += 1
            except Exception:  # noqa: BLE001 - a dead socket must not break the others
                await self.disconnect(user_id, websocket)
        return delivered

    async def broadcast(self, user_ids: list[uuid.UUID], payload: dict) -> int:
        total = 0
        for user_id in user_ids:
            total += await self.send_to(user_id, payload)
        return total


manager = ConnectionManager()


def message_event(message, *, sender_id: uuid.UUID) -> dict:
    return {
        "type": "message.created",
        "conversation_id": str(message.conversation_id),
        "message": {
            "id": str(message.id),
            "conversation_id": str(message.conversation_id),
            "sender_id": str(sender_id),
            "body": message.body,
            "media_id": str(message.media_id) if message.media_id else None,
            "reply_to_id": str(message.reply_to_id) if message.reply_to_id else None,
            "created_at": message.created_at.isoformat(),
        },
    }
