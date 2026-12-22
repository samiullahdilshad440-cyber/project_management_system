import json

from fastapi import APIRouter, Depends, HTTPException

from ..config import DEPARTMENTS
from ..db import db
from ..redis_client import r
from ..security import current_user

router = APIRouter(prefix="/api", tags=["directory"])

CACHE_TTL = 60


def cache_key(dept: str) -> str:
    return f"directory:{dept}"


async def invalidate_directory(dept: str | None = None) -> None:
    keys = [cache_key(dept)] if dept else [cache_key(d) for d in DEPARTMENTS]
    await r().delete(*keys)


@router.get("/departments")
async def departments():
    return DEPARTMENTS


@router.get("/teachers")
async def teachers_by_department(department: str, _user: dict = Depends(current_user)):
    """Supervisors and co-supervisors of one department, with how many groups each already has."""
    if department not in DEPARTMENTS:
        raise HTTPException(404, "Unknown department")
    if cached := await r().get(cache_key(department)):
        return json.loads(cached)

    teachers = await db().users.find({"role": "teacher", "department": department}).sort("name", 1).to_list()
    ids = [t["_id"] for t in teachers]
    sup_load = {
        row["_id"]: row["n"]
        async for row in await db().projects.aggregate(
            [{"$match": {"supervisor_id": {"$in": ids}}}, {"$group": {"_id": "$supervisor_id", "n": {"$sum": 1}}}]
        )
    }
    co_load = {
        row["_id"]: row["n"]
        async for row in await db().projects.aggregate(
            [{"$match": {"co_supervisor_id": {"$in": ids}}}, {"$group": {"_id": "$co_supervisor_id", "n": {"$sum": 1}}}]
        )
    }

    def card(t: dict, load: int) -> dict:
        cap = t.get("max_groups", 5)
        return {
            "id": str(t["_id"]),
            "name": t["name"],
            "email": t["email"],
            "designation": t.get("designation", ""),
            "avatar": t.get("avatar"),
            "groups": load,
            "max_groups": cap,
            "full": load >= cap,
        }

    result = {
        "department": department,
        "supervisors": [card(t, sup_load.get(t["_id"], 0)) for t in teachers if t.get("can_supervise", True)],
        "co_supervisors": [card(t, co_load.get(t["_id"], 0)) for t in teachers if t.get("can_co_supervise", True)],
    }
    await r().set(cache_key(department), json.dumps(result), ex=CACHE_TTL)
    return result
