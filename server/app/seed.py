"""Load the teacher directory from seed/teachers.json into MongoDB.

Run:  python -m app.seed            (adds new teachers, updates existing ones)

A teacher is matched by email. When that person signs in with Google using the same
Gmail address, they get the teacher dashboard; everyone else is a student.

Changing a teacher's email in teachers.json keeps the same teacher record (matched by
name + department), so their groups, upload sections, chats and notifications stay
with them. If an older run already left a duplicate behind, it is merged into the
teacher that is in the file.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

from .config import BASE_DIR, DEPARTMENTS
from .db import close_mongo, connect_mongo, db

log = logging.getLogger("fyp.seed")
# seed/teachers.local.json (git-ignored) holds the real faculty Gmail addresses; the
# committed seed/teachers.json only has @example.com placeholders.
_LOCAL_SEED = BASE_DIR / "seed" / "teachers.local.json"
SEED_FILE = _LOCAL_SEED if _LOCAL_SEED.exists() else BASE_DIR / "seed" / "teachers.json"

# Every place a user id is stored, so a duplicate teacher can be merged without losing links.
USER_REFS = [
    ("projects", "supervisor_id"),
    ("projects", "co_supervisor_id"),
    ("sections", "teacher_id"),
    ("messages", "sender_id"),
    ("submissions", "uploaded_by"),
    ("notifications", "user_id"),
]


async def merge_user(old_id, new_id) -> None:
    """Point everything that referenced old_id at new_id, then delete the old user."""
    for coll, field in USER_REFS:
        # notifications keep the id as a string; everything else as an ObjectId
        for old, new in ((old_id, new_id), (str(old_id), str(new_id))):
            res = await db()[coll].update_many({field: old}, {"$set": {field: new}})
            if res.modified_count:
                log.info("  %s.%s: moved %d", coll, field, res.modified_count)
    await db().users.delete_one({"_id": old_id})


async def seed_teachers() -> int:
    teachers = json.loads(SEED_FILE.read_text())
    file_emails = {t["email"].strip().lower() for t in teachers}
    count = 0
    for t in teachers:
        if t["department"] not in DEPARTMENTS:
            raise ValueError(f"{t['email']}: unknown department {t['department']!r}")
        email = t["email"].strip().lower()
        existing = await db().users.find_one({"email": email})
        if existing and existing["role"] == "student" and await db().projects.find_one({"student_id": existing["_id"]}):
            log.warning("Skipping %s: already registered as a student with a project", email)
            continue

        # Same teacher under an email that is no longer in the file: the email was changed.
        stale_query = {
            "role": "teacher",
            "name": t["name"],
            "department": t["department"],
            "email": {"$nin": list(file_emails)},
        }
        if not existing:
            stale = await db().users.find_one(stale_query)
            if stale:
                log.info("%s: email changed %s -> %s", t["name"], stale["email"], email)
                await db().users.update_one({"_id": stale["_id"]}, {"$set": {"email": email}})
        else:
            async for stale in db().users.find(stale_query):
                log.info("%s: merging duplicate %s into %s", t["name"], stale["email"], email)
                await merge_user(stale["_id"], existing["_id"])

        await db().users.update_one(
            {"email": email},
            {
                "$set": {
                    "name": t["name"],
                    "role": "teacher",
                    "department": t["department"],
                    "designation": t.get("designation", ""),
                    "can_supervise": t.get("can_supervise", True),
                    "can_co_supervise": t.get("can_co_supervise", True),
                    "max_groups": t.get("max_groups", 5),
                },
                "$setOnInsert": {"email": email, "created_at": datetime.now(timezone.utc)},
            },
            upsert=True,
        )
        count += 1

    async for t in db().users.find({"role": "teacher", "email": {"$nin": list(file_emails)}}):
        log.warning("Teacher %s <%s> is in the database but not in teachers.json", t["name"], t["email"])
    return count


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    await connect_mongo()
    n = await seed_teachers()
    print(f"Saved {n} teachers")
    await close_mongo()


if __name__ == "__main__":
    asyncio.run(main())
