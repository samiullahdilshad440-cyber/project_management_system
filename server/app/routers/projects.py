from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from pymongo.errors import DuplicateKeyError

from ..config import DEPARTMENTS
from ..db import clean, db, oid
from ..realtime import hub, notify
from ..security import current_user, require_role
from .teachers import invalidate_directory

router = APIRouter(prefix="/api/projects", tags=["projects"])

MAX_MEMBERS = 3  # team members besides the group leader


class Member(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    reg_no: str = Field(min_length=3, max_length=30)

    @field_validator("name", "reg_no")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class ProjectIn(BaseModel):
    leader: Member
    members: list[Member] = Field(default_factory=list, max_length=MAX_MEMBERS)
    department: str
    supervisor_id: str
    co_supervisor_id: str | None = None
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=20, max_length=4000)

    @model_validator(mode="after")
    def check(self):
        if self.department not in DEPARTMENTS:
            raise ValueError("Unknown department")
        regs = [m.reg_no.upper() for m in [self.leader, *self.members]]
        if len(regs) != len(set(regs)):
            raise ValueError("Each team member needs a different registration number")
        if self.co_supervisor_id and self.co_supervisor_id == self.supervisor_id:
            raise ValueError("Supervisor and co-supervisor must be different people")
        return self


class ReviewIn(BaseModel):
    status: Literal["approved", "changes_requested", "rejected"]
    feedback: str = Field(default="", max_length=2000)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


# ---------- helpers ----------

def participants(project: dict) -> list[str]:
    ids = [project["student_id"], project["supervisor_id"], project.get("co_supervisor_id")]
    return [str(i) for i in ids if i]


async def get_project_for(user: dict, project_id: str) -> dict:
    project = await db().projects.find_one({"_id": oid(project_id)})
    if not project or str(user["_id"]) not in participants(project):
        raise HTTPException(404, "Project not found")
    return project


async def expand(project: dict) -> dict:
    """Attach supervisor / co-supervisor / student profiles."""
    ids = [i for i in (project["supervisor_id"], project.get("co_supervisor_id"), project["student_id"]) if i]
    people = {u["_id"]: u async for u in db().users.find({"_id": {"$in": ids}})}

    def person(uid):
        u = people.get(uid)
        if not u:
            return None
        return {"id": str(u["_id"]), "name": u["name"], "email": u["email"],
                "designation": u.get("designation", ""), "avatar": u.get("avatar")}

    out = clean(project)
    out["supervisor"] = person(project["supervisor_id"])
    out["co_supervisor"] = person(project.get("co_supervisor_id"))
    out["student"] = person(project["student_id"])
    return out


async def validate_teacher(teacher_id: str, department: str, flag: str, load_field: str, label: str) -> dict:
    t = await db().users.find_one({"_id": oid(teacher_id), "role": "teacher"})
    if not t or t.get("department") != department or not t.get(flag, True):
        raise HTTPException(400, f"Pick a {label} from the {department} department")
    load = await db().projects.count_documents({load_field: t["_id"]})
    return t if load < t.get("max_groups", 5) else None


# ---------- student ----------

@router.get("/mine")
async def my_project(user: dict = Depends(require_role("student"))):
    p = await db().projects.find_one({"student_id": user["_id"]})
    return await expand(p) if p else None


async def _apply(body: ProjectIn, user: dict, existing: dict | None) -> dict:
    keep_sup = existing and str(existing["supervisor_id"]) == body.supervisor_id
    sup = await validate_teacher(body.supervisor_id, body.department, "can_supervise", "supervisor_id", "supervisor")
    if sup is None and not keep_sup:
        raise HTTPException(400, "That supervisor has no free slots left")
    if sup is None:
        sup = await db().users.find_one({"_id": existing["supervisor_id"]})

    co = None
    if body.co_supervisor_id:
        keep_co = existing and str(existing.get("co_supervisor_id")) == body.co_supervisor_id
        co = await validate_teacher(
            body.co_supervisor_id, body.department, "can_co_supervise", "co_supervisor_id", "co-supervisor"
        )
        if co is None and not keep_co:
            raise HTTPException(400, "That co-supervisor has no free slots left")
        if co is None:
            co = await db().users.find_one({"_id": existing["co_supervisor_id"]})

    now = datetime.now(timezone.utc)
    return {
        "student_id": user["_id"],
        "leader": body.leader.model_dump(),
        "members": [m.model_dump() for m in body.members],
        "department": body.department,
        "supervisor_id": sup["_id"],
        "co_supervisor_id": co["_id"] if co else None,
        "title": body.title.strip(),
        "description": body.description.strip(),
        "status": "pending",
        "feedback": "",
        "updated_at": now,
    }


@router.post("", status_code=201)
async def create_project(body: ProjectIn, user: dict = Depends(require_role("student"))):
    if await db().projects.find_one({"student_id": user["_id"]}):
        raise HTTPException(409, "You have already registered a project")
    doc = await _apply(body, user, None)
    doc["created_at"] = doc["updated_at"]
    try:
        doc["_id"] = (await db().projects.insert_one(doc)).inserted_id
    except DuplicateKeyError:
        raise HTTPException(409, "You have already registered a project")
    await invalidate_directory(body.department)
    await notify(
        [str(doc["supervisor_id"]), str(doc["co_supervisor_id"] or "")],
        kind="project",
        title="New FYP group request",
        body=f"{body.leader.name} registered “{doc['title']}”.",
        link=f"/projects/{doc['_id']}",
    )
    return await expand(doc)


@router.put("/mine")
async def update_project(body: ProjectIn, user: dict = Depends(require_role("student"))):
    existing = await db().projects.find_one({"student_id": user["_id"]})
    if not existing:
        raise HTTPException(404, "No project yet")
    if existing["status"] == "approved":
        raise HTTPException(400, "Your project is approved; ask your supervisor before changing it")
    doc = await _apply(body, user, existing)
    await db().projects.update_one({"_id": existing["_id"]}, {"$set": doc})
    await invalidate_directory()
    doc["_id"], doc["created_at"] = existing["_id"], existing["created_at"]
    await notify(
        [str(doc["supervisor_id"]), str(doc["co_supervisor_id"] or "")],
        kind="project",
        title="Project resubmitted",
        body=f"“{doc['title']}” was updated and is waiting for review.",
        link=f"/projects/{doc['_id']}",
    )
    return await expand(doc)


# ---------- teacher ----------

@router.get("")
async def supervised_projects(user: dict = Depends(require_role("teacher"))):
    cursor = db().projects.find(
        {"$or": [{"supervisor_id": user["_id"]}, {"co_supervisor_id": user["_id"]}]}
    ).sort("created_at", -1)
    out = []
    async for p in cursor:
        e = await expand(p)
        e["my_role"] = "supervisor" if p["supervisor_id"] == user["_id"] else "co_supervisor"
        out.append(e)
    return out


@router.post("/{project_id}/review")
async def review_project(project_id: str, body: ReviewIn, user: dict = Depends(require_role("teacher"))):
    project = await get_project_for(user, project_id)
    if project["supervisor_id"] != user["_id"]:
        raise HTTPException(403, "Only the main supervisor can review the proposal")
    await db().projects.update_one(
        {"_id": project["_id"]},
        {"$set": {"status": body.status, "feedback": body.feedback, "updated_at": datetime.now(timezone.utc)}},
    )
    label = {"approved": "approved", "changes_requested": "needs changes", "rejected": "was rejected"}[body.status]
    await notify(
        [str(project["student_id"])],
        kind="review",
        title=f"Your proposal {label}",
        body=body.feedback or f"{user['name']} reviewed “{project['title']}”.",
        link="/dashboard",
    )
    project.update(status=body.status, feedback=body.feedback)
    return await expand(project)


# ---------- shared ----------

@router.get("/{project_id}")
async def get_project(project_id: str, user: dict = Depends(current_user)):
    project = await get_project_for(user, project_id)
    out = await expand(project)
    out["online"] = {uid: await hub.is_online(uid) for uid in participants(project)}
    return out


@router.get("/{project_id}/messages")
async def list_messages(project_id: str, before: datetime | None = None, limit: int = 50,
                        user: dict = Depends(current_user)):
    project = await get_project_for(user, project_id)
    q: dict = {"project_id": project["_id"]}
    if before:
        q["created_at"] = {"$lt": before}
    rows = await db().messages.find(q).sort("created_at", -1).limit(min(limit, 100)).to_list()
    return [clean(m) for m in reversed(rows)]


async def send_message(user: dict, project_id: str, text: str) -> dict:
    project = await get_project_for(user, project_id)
    text = text.strip()
    if not text:
        raise HTTPException(400, "Empty message")
    msg = {
        "project_id": project["_id"],
        "sender_id": user["_id"],
        "sender_name": user["name"],
        "sender_role": user["role"],
        "text": text[:4000],
        "created_at": datetime.now(timezone.utc),
    }
    msg["_id"] = (await db().messages.insert_one(msg)).inserted_id
    data = clean(msg)
    everyone = participants(project)
    await hub.publish(everyone, {"type": "chat.message", "message": data})
    others = [u for u in everyone if u != str(user["_id"])]
    preview = text if len(text) <= 90 else text[:87] + "…"
    await notify(others, kind="chat", title=f"New message from {user['name']}", body=preview,
                 link=f"/projects/{project['_id']}?tab=chat")
    return data


@router.post("/{project_id}/messages", status_code=201)
async def post_message(project_id: str, body: MessageIn, user: dict = Depends(current_user)):
    return await send_message(user, project_id, body.text)
