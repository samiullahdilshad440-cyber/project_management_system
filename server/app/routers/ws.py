import json
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from ..realtime import hub
from ..security import ws_user
from .projects import get_project_for, participants, send_message

router = APIRouter()
log = logging.getLogger("fyp.ws")


@router.websocket("/api/ws")
async def websocket(ws: WebSocket):
    user = await ws_user(ws)
    await ws.accept()
    if not user:
        await ws.close(code=4401, reason="Not authenticated")
        return
    uid = str(user["_id"])
    await hub.connect(uid, ws)
    await ws.send_json({"type": "ready", "user_id": uid})
    try:
        while True:
            try:
                data = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                continue
            kind = data.get("type")
            try:
                if kind == "ping":
                    await ws.send_json({"type": "pong"})
                elif kind == "chat.send":
                    await send_message(user, str(data.get("project_id", "")), str(data.get("text", "")))
                elif kind == "chat.typing":
                    project = await get_project_for(user, str(data.get("project_id", "")))
                    others = [p for p in participants(project) if p != uid]
                    await hub.publish(others, {"type": "chat.typing", "project_id": str(project["_id"]),
                                               "user_id": uid, "name": user["name"]})
            except HTTPException as exc:
                await ws.send_json({"type": "error", "message": exc.detail})
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(uid, ws)
