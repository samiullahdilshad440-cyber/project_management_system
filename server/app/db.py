from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from .config import get_settings

_client: AsyncMongoClient | None = None


def db():
    assert _client is not None, "Mongo not connected"
    return _client[get_settings().mongo_db]


async def connect_mongo() -> None:
    global _client
    _client = AsyncMongoClient(get_settings().mongo_uri, tz_aware=True)
    d = db()
    await d.users.create_index("email", unique=True)
    await d.users.create_index([("role", ASCENDING), ("department", ASCENDING)])
    await d.projects.create_index("student_id", unique=True)
    await d.projects.create_index("supervisor_id")
    await d.projects.create_index("co_supervisor_id")
    await d.messages.create_index([("project_id", ASCENDING), ("created_at", DESCENDING)])
    await d.notifications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await d.submissions.create_index([("section_id", ASCENDING), ("project_id", ASCENDING)], unique=True)


async def close_mongo() -> None:
    if _client is not None:
        await _client.close()


def oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(404, "Not found")


def clean(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Turn a Mongo document into JSON-friendly data (ObjectId -> str, _id -> id)."""
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if k in ("password_hash", "stored_name"):
            continue
        key = "id" if k == "_id" else k
        if isinstance(v, ObjectId):
            v = str(v)
        elif isinstance(v, dict):
            v = clean(v)
        elif isinstance(v, list):
            v = [clean(i) if isinstance(i, dict) else str(i) if isinstance(i, ObjectId) else i for i in v]
        out[key] = v
    return out
