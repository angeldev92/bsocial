"""Websocket endpoint for live messages.

Authentication uses the same access token as the REST API, passed as a query
parameter because a browser websocket cannot set an Authorization header. The
token is verified before the socket is accepted, and a bad token closes with 4401
so the client knows to refresh instead of retrying blindly.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.security import decode_jwt
from app.db.session import SessionLocal
from app.models import Session as UserSession
from app.models import User
from app.models.enums import UserStatus
from app.services import messaging as messaging_service
from app.services import realtime

router = APIRouter(tags=["messages"])

CLOSE_UNAUTHORIZED = 4401


def _authenticate(token: str) -> User | None:
    try:
        payload = decode_jwt(token, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"]) if payload.get("sid") else None
    except Exception:  # noqa: BLE001 - any token problem is a 4401 close
        return None

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        session = db.get(UserSession, session_id) if session_id else None
        if user is None or user.status != UserStatus.ACTIVE:
            return None
        if session is None or session.revoked_at is not None:
            return None
        db.expunge(user)
        return user
    finally:
        db.close()


@router.websocket("/ws/messages")
async def messages_socket(websocket: WebSocket, token: Annotated[str, Query()] = "") -> None:
    user = _authenticate(token)
    if user is None:
        await websocket.close(code=CLOSE_UNAUTHORIZED)
        return

    await realtime.manager.connect(user.id, websocket)
    try:
        await websocket.send_json({"type": "ready", "user_id": str(user.id)})
        while True:
            data = await websocket.receive_json()
            action = data.get("type")

            if action == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if action == "typing":
                conversation_id = data.get("conversation_id")
                if not conversation_id:
                    continue
                db = SessionLocal()
                try:
                    conversation = messaging_service.get_conversation(
                        db, uuid.UUID(str(conversation_id)), user
                    )
                    recipients = [
                        other
                        for other in messaging_service.participant_ids(db, conversation.id)
                        if other != user.id
                    ]
                except Exception:  # noqa: BLE001 - a bad conversation id is ignored
                    db.close()
                    continue
                db.close()
                await realtime.manager.broadcast(
                    recipients,
                    {
                        "type": "typing",
                        "conversation_id": str(conversation_id),
                        "user_id": str(user.id),
                    },
                )
                continue

            if action == "message":
                conversation_id = data.get("conversation_id")
                body = str(data.get("body") or "")
                media_id = data.get("media_id")
                if not conversation_id:
                    continue
                db = SessionLocal()
                try:
                    conversation = messaging_service.get_conversation(
                        db, uuid.UUID(str(conversation_id)), user
                    )
                    message = messaging_service.send_message(
                        db,
                        user,
                        conversation,
                        body,
                        uuid.UUID(str(media_id)) if media_id else None,
                        reply_to_id=uuid.UUID(str(data["reply_to_id"])) if data.get("reply_to_id") else None,
                    )
                    db.commit()
                    recipients = messaging_service.participant_ids(db, conversation.id)
                    event = realtime.message_event(message, sender_id=user.id)
                except Exception as exc:  # noqa: BLE001 - report the failure to the sender
                    db.rollback()
                    await websocket.send_json({"type": "error", "message": str(exc)})
                    continue
                finally:
                    db.close()
                await realtime.manager.broadcast(recipients, event)
                continue

            await websocket.send_json({"type": "error", "message": "Unknown action"})
    except WebSocketDisconnect:
        pass
    finally:
        await realtime.manager.disconnect(user.id, websocket)


__all__ = ["router"]
