"""WebSocket hub.

Every API worker keeps its own sockets. Events are published to a Redis channel and each
worker's listener delivers them to the sockets it holds, so this scales past one process.
"""

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Iterable

from fastapi import WebSocket

from .db import clean, db
from .redis_client import r

log = logging.getLogger("fyp.realtime")
CHANNEL = "fyp:events"


class Hub:
    def __init__(self) -> None:
        self.sockets: dict[str, set[WebSocket]] = defaultdict(set)
        self._task: asyncio.Task | None = None

    async def connect(self, user_id: str, ws: WebSocket) -> None:
        self.sockets[user_id].add(ws)
        await r().incr(f"online:{user_id}")

    async def disconnect(self, user_id: str, ws: WebSocket) -> None:
        self.sockets[user_id].discard(ws)
        if not self.sockets[user_id]:
            self.sockets.pop(user_id, None)
        left = await r().decr(f"online:{user_id}")
        if left <= 0:
            await r().delete(f"online:{user_id}")

    async def is_online(self, user_id: str) -> bool:
        return bool(await r().exists(f"online:{user_id}"))

    async def publish(self, user_ids: Iterable[str], event: dict[str, Any]) -> None:
        payload = json.dumps({"to": sorted(set(user_ids)), "event": event}, default=str)
        await r().publish(CHANNEL, payload)

    async def _deliver(self, raw: str) -> None:
        data = json.loads(raw)
        text = json.dumps(data["event"], default=str)
        for uid in data["to"]:
            for ws in list(self.sockets.get(uid, ())):
                try:
                    await ws.send_text(text)
                except Exception:  # noqa: BLE001 - dead socket, the reader loop cleans it up
                    pass

    async def _listen(self) -> None:
        while True:
            try:
                pubsub = r().pubsub()
                await pubsub.subscribe(CHANNEL)
                async for msg in pubsub.listen():
                    if msg.get("type") == "message":
                        await self._deliver(msg["data"])
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("pub/sub listener error, retrying: %s", exc)
                await asyncio.sleep(1)

    def start(self) -> None:
        self._task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()


hub = Hub()


async def notify(
    user_ids: Iterable[str], *, kind: str, title: str, body: str = "", link: str = ""
) -> None:
    """Store a notification for each user and push it live."""
    ids = [u for u in set(user_ids) if u]
    if not ids:
        return
    now = datetime.now(timezone.utc)
    docs = [
        {"user_id": uid, "kind": kind, "title": title, "body": body, "link": link, "read": False, "created_at": now}
        for uid in ids
    ]
    await db().notifications.insert_many(docs)
    for d in docs:
        await hub.publish([d["user_id"]], {"type": "notification", "notification": clean(d)})
