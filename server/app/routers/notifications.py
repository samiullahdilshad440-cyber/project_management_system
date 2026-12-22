from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..db import clean, db, oid
from ..security import current_user

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class ReadIn(BaseModel):
    link: str | None = None  # mark every notification pointing at this page as read


@router.get("")
async def list_notifications(user: dict = Depends(current_user)):
    uid = str(user["_id"])
    rows = await db().notifications.find({"user_id": uid}).sort("created_at", -1).limit(40).to_list()
    unread = await db().notifications.count_documents({"user_id": uid, "read": False})
    return {"items": [clean(n) for n in rows], "unread": unread}


@router.post("/{notification_id}/read")
async def mark_read(notification_id: str, user: dict = Depends(current_user)):
    await db().notifications.update_one({"_id": oid(notification_id), "user_id": str(user["_id"])},
                                        {"$set": {"read": True}})
    return {"ok": True}


@router.post("/read")
async def mark_many_read(body: ReadIn, user: dict = Depends(current_user)):
    q: dict = {"user_id": str(user["_id"]), "read": False}
    if body.link:
        q["link"] = body.link
    res = await db().notifications.update_many(q, {"$set": {"read": True}})
    return {"updated": res.modified_count}
