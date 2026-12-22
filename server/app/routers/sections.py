"""Upload sections: a teacher opens a slot (e.g. "Proposal", "Mid-term report") and every
group they supervise or co-supervise can upload one file into it (re-uploading replaces it)."""

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from ..config import get_settings
from ..db import clean, db, oid
from ..realtime import notify
from ..security import current_user, require_role
from .projects import get_project_for, participants

router = APIRouter(prefix="/api", tags=["uploads"])

ALLOWED = {"pdf", "doc", "docx", "ppt", "pptx", "zip", "rar", "txt", "md", "png", "jpg", "jpeg"}


class SectionIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    deadline: datetime | None = None
    allowed_types: list[str] = Field(default_factory=lambda: ["pdf", "docx"])

    @field_validator("allowed_types")
    @classmethod
    def check_types(cls, v: list[str]) -> list[str]:
        v = sorted({t.lower().lstrip(".") for t in v})
        bad = [t for t in v if t not in ALLOWED]
        if bad or not v:
            raise ValueError(f"Allowed file types are: {', '.join(sorted(ALLOWED))}")
        return v


def teacher_projects_query(teacher_id) -> dict:
    return {"$or": [{"supervisor_id": teacher_id}, {"co_supervisor_id": teacher_id}]}


def section_out(s: dict) -> dict:
    out = clean(s)
    out["teacher_name"] = s.get("teacher_name", "")
    return out


# ---------- teacher ----------

@router.post("/sections", status_code=201)
async def create_section(body: SectionIn, user: dict = Depends(require_role("teacher"))):
    doc = {
        **body.model_dump(),
        "teacher_id": user["_id"],
        "teacher_name": user["name"],
        "created_at": datetime.now(timezone.utc),
    }
    doc["_id"] = (await db().sections.insert_one(doc)).inserted_id
    students = [str(p["student_id"]) async for p in db().projects.find(teacher_projects_query(user["_id"]))]
    due = f" Due {body.deadline:%d %b %Y}." if body.deadline else ""
    await notify(students, kind="upload", title=f"New upload: {body.title}",
                 body=f"{user['name']} opened a submission slot.{due}", link="/dashboard")
    return section_out(doc) | {"submitted": 0}


@router.get("/sections")
async def list_sections(user: dict = Depends(current_user)):
    """Teacher: the sections they own, with counts. Student: the sections open to their group."""
    if user["role"] == "teacher":
        groups = await db().projects.count_documents(teacher_projects_query(user["_id"]))
        out = []
        async for s in db().sections.find({"teacher_id": user["_id"]}).sort("created_at", -1):
            n = await db().submissions.count_documents({"section_id": s["_id"]})
            out.append(section_out(s) | {"submitted": n, "groups": groups})
        return out

    project = await db().projects.find_one({"student_id": user["_id"]})
    if not project:
        return []
    return await sections_for_project(project)


async def sections_for_project(project: dict) -> list[dict]:
    teachers = [t for t in (project["supervisor_id"], project.get("co_supervisor_id")) if t]
    subs = {s["section_id"]: s async for s in db().submissions.find({"project_id": project["_id"]})}
    out = []
    async for s in db().sections.find({"teacher_id": {"$in": teachers}}).sort("created_at", -1):
        out.append(section_out(s) | {"submission": clean(subs.get(s["_id"]))})
    return out


@router.delete("/sections/{section_id}")
async def delete_section(section_id: str, user: dict = Depends(require_role("teacher"))):
    s = await db().sections.find_one({"_id": oid(section_id), "teacher_id": user["_id"]})
    if not s:
        raise HTTPException(404, "Section not found")
    async for sub in db().submissions.find({"section_id": s["_id"]}):
        (get_settings().upload_dir / sub["stored_name"]).unlink(missing_ok=True)
    await db().submissions.delete_many({"section_id": s["_id"]})
    await db().sections.delete_one({"_id": s["_id"]})
    return {"ok": True}


@router.get("/sections/{section_id}/submissions")
async def section_submissions(section_id: str, user: dict = Depends(require_role("teacher"))):
    s = await db().sections.find_one({"_id": oid(section_id), "teacher_id": user["_id"]})
    if not s:
        raise HTTPException(404, "Section not found")
    subs = {x["project_id"]: x async for x in db().submissions.find({"section_id": s["_id"]})}
    rows = []
    async for p in db().projects.find(teacher_projects_query(user["_id"])).sort("title", 1):
        rows.append({
            "project_id": str(p["_id"]),
            "title": p["title"],
            "leader": p["leader"],
            "submission": clean(subs.get(p["_id"])),
        })
    return {"section": section_out(s), "rows": rows}


# ---------- student ----------

@router.post("/sections/{section_id}/submit", status_code=201)
async def submit(section_id: str, file: UploadFile = File(...), user: dict = Depends(require_role("student"))):
    project = await db().projects.find_one({"student_id": user["_id"]})
    if not project:
        raise HTTPException(400, "Register your project first")
    s = await db().sections.find_one({"_id": oid(section_id)})
    if not s or s["teacher_id"] not in (project["supervisor_id"], project.get("co_supervisor_id")):
        raise HTTPException(404, "Section not found")

    original = Path(file.filename or "upload").name
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in s["allowed_types"]:
        raise HTTPException(400, f"Upload one of: {', '.join(s['allowed_types'])}")

    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.{ext}"
    dest = settings.upload_dir / stored
    limit = settings.max_upload_mb * 1024 * 1024
    size = 0
    with dest.open("wb") as fh:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                fh.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
            fh.write(chunk)

    now = datetime.now(timezone.utc)
    late = bool(s.get("deadline") and now > s["deadline"])
    old = await db().submissions.find_one({"section_id": s["_id"], "project_id": project["_id"]})
    doc = {
        "section_id": s["_id"],
        "project_id": project["_id"],
        "filename": original,
        "stored_name": stored,
        "size": size,
        "uploaded_by": user["_id"],
        "uploaded_at": now,
        "late": late,
    }
    await db().submissions.update_one(
        {"section_id": s["_id"], "project_id": project["_id"]}, {"$set": doc}, upsert=True
    )
    if old:
        (settings.upload_dir / old["stored_name"]).unlink(missing_ok=True)
    saved = await db().submissions.find_one({"section_id": s["_id"], "project_id": project["_id"]})

    await notify([str(s["teacher_id"])], kind="upload",
                 title=f"{s['title']}: new submission" + (" (late)" if late else ""),
                 body=f"{project['leader']['name']} uploaded {original} for “{project['title']}”.",
                 link=f"/projects/{project['_id']}?tab=files")
    return clean(saved)


# ---------- shared ----------

@router.get("/projects/{project_id}/sections")
async def project_sections(project_id: str, user: dict = Depends(current_user)):
    project = await get_project_for(user, project_id)
    return await sections_for_project(project)


@router.get("/submissions/{submission_id}/download")
async def download(submission_id: str, user: dict = Depends(current_user)):
    sub = await db().submissions.find_one({"_id": oid(submission_id)})
    if not sub:
        raise HTTPException(404, "File not found")
    project = await db().projects.find_one({"_id": sub["project_id"]})
    if not project or str(user["_id"]) not in participants(project):
        raise HTTPException(404, "File not found")
    path = get_settings().upload_dir / sub["stored_name"]
    if not path.exists():
        raise HTTPException(404, "File is missing on the server")
    return FileResponse(path, filename=sub["filename"])
