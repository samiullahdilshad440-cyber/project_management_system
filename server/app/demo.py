"""Sample data for the public demo (DEMO_MODE=true).

On every start the demo database is wiped and refilled, so visitors always see the same
groups, reviews, chat and uploads, and anything they change is gone after the next restart.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from .config import get_settings
from .db import db
from .seed import seed_teachers
from .security import hash_password

log = logging.getLogger("fyp.demo")

DEMO_PASSWORD = "demo1234"
DEMO_TEACHER = "ayesha.malik.cs@example.com"
DEMO_STUDENT = "ali.raza@students.example.com"
CO_SUPERVISOR = "imran.qureshi.cs@example.com"

GROUPS = [
    ("Ali Raza", DEMO_STUDENT, "FA23-BCS-101", [("Sara Khan", "FA23-BCS-102"), ("Usman Tariq", "FA23-BCS-103")],
     "Smart Attendance with Face Recognition",
     "A web app that marks classroom attendance from a camera feed using face embeddings, "
     "with a teacher dashboard and monthly reports.",
     "approved", "Strong proposal. Start with the dataset collection plan."),
    ("Hira Batool", "hira.batool@students.example.com", "FA23-BCS-114", [("Ahmed Nawaz", "FA23-BCS-115")],
     "Urdu News Summarizer using Transformers",
     "Fine-tunes a multilingual transformer to produce short Urdu summaries of news articles, "
     "served through a FastAPI endpoint.",
     "changes_requested", "Please add how you will evaluate summary quality (ROUGE + human rating)."),
    ("Bilal Ahmed", "bilal.ahmed@students.example.com", "FA23-BCS-127",
     [("Zainab Ali", "FA23-BCS-128"), ("Hamza Iqbal", "FA23-BCS-129")],
     "Crop Disease Detection Mobile App",
     "A mobile app that detects wheat and rice leaf diseases from photos with a lightweight CNN "
     "and suggests treatments.",
     "pending", ""),
    ("Fatima Noor", "fatima.noor@students.example.com", "FA23-BCS-140", [],
     "Campus Lost & Found Portal",
     "A real-time lost-and-found board for the campus with image matching and in-app chat "
     "between finder and owner.",
     "pending", ""),
]

DEMO_EMAILS = {DEMO_TEACHER, *(g[1] for g in GROUPS)}

CHAT = [
    ("student", "Assalam o Alaikum ma'am, we have uploaded the mid-term report draft."),
    ("teacher", "Thanks Ali. The architecture section looks good. Which face-embedding model are you using?"),
    ("student", "We are testing FaceNet and ArcFace. ArcFace gives 96% accuracy on our class dataset so far."),
    ("teacher", "Great. Add a confusion matrix and the false-match rate to the report."),
    ("student", "Sure, we will add both by Friday."),
]


def _placeholder_pdf(title: str) -> bytes:
    text = f"FYP Portal demo file: {title}".replace("(", "").replace(")", "")
    body = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(body)).encode() + b" >>\nstream\n" + body + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


async def reset_demo_data() -> None:
    s = get_settings()
    if not s.mongo_db.endswith("_demo"):  # second guard on top of the config check
        raise RuntimeError("Refusing to reset a database whose name does not end in '_demo'")
    d = db()
    for name in ("users", "projects", "messages", "sections", "submissions", "notifications"):
        await d[name].delete_many({})
    await seed_teachers()

    now = datetime.now(timezone.utc)
    pw = hash_password(DEMO_PASSWORD)
    await d.users.update_one({"email": DEMO_TEACHER}, {"$set": {"password_hash": pw}})
    teacher = await d.users.find_one({"email": DEMO_TEACHER})
    co = await d.users.find_one({"email": CO_SUPERVISOR})

    projects = {}
    for i, (name, email, reg, members, title, desc, status, feedback) in enumerate(GROUPS):
        student_id = (await d.users.insert_one({
            "name": name, "email": email, "password_hash": pw, "role": "student",
            "created_at": now - timedelta(days=20),
        })).inserted_id
        created = now - timedelta(days=14 - i)
        doc = {
            "student_id": student_id,
            "leader": {"name": name, "reg_no": reg},
            "members": [{"name": n, "reg_no": r} for n, r in members],
            "department": "Computer Science",
            "supervisor_id": teacher["_id"],
            "co_supervisor_id": co["_id"],
            "title": title, "description": desc, "status": status, "feedback": feedback,
            "created_at": created, "updated_at": created + timedelta(days=2 if feedback else 0),
        }
        doc["_id"] = (await d.projects.insert_one(doc)).inserted_id
        projects[title] = doc
        await d.notifications.insert_one({
            "user_id": str(teacher["_id"]), "kind": "project", "title": "New FYP group request",
            "body": f"{name} registered “{title}”.", "link": f"/projects/{doc['_id']}",
            "read": status != "pending", "created_at": created,
        })

    main = projects["Smart Attendance with Face Recognition"]
    for n, (who, text) in enumerate(CHAT):
        sender = teacher if who == "teacher" else {"_id": main["student_id"], "name": "Ali Raza", "role": "student"}
        await d.messages.insert_one({
            "project_id": main["_id"], "sender_id": sender["_id"], "sender_name": sender["name"],
            "sender_role": sender["role"], "text": text,
            "created_at": now - timedelta(hours=3) + timedelta(minutes=7 * n),
        })

    s.upload_dir.mkdir(parents=True, exist_ok=True)
    sections = [
        ("Project Proposal", "Upload the signed proposal document.", now - timedelta(days=2), ["pdf", "docx"]),
        ("Mid-term Report", "Progress report with system design and first results.", now + timedelta(days=12), ["pdf"]),
    ]
    section_ids = []
    for k, (title, desc, deadline, types) in enumerate(sections):
        section_ids.append((await d.sections.insert_one({
            "title": title, "description": desc, "deadline": deadline, "allowed_types": types,
            "teacher_id": teacher["_id"], "teacher_name": teacher["name"],
            "created_at": now - timedelta(days=10 - 5 * k),
        })).inserted_id)

    uploads = [
        (0, "Smart Attendance with Face Recognition", "Proposal_SmartAttendance.pdf", now - timedelta(days=1)),
        (0, "Crop Disease Detection Mobile App", "CropDisease_Proposal.pdf", now - timedelta(days=4)),
        (1, "Smart Attendance with Face Recognition", "MidTerm_Report_v1.pdf", now - timedelta(hours=4)),
    ]
    for sec, title, filename, when in uploads:
        stored = f"{uuid.uuid4().hex}.pdf"
        data = _placeholder_pdf(filename)
        (s.upload_dir / stored).write_bytes(data)
        await d.submissions.insert_one({
            "section_id": section_ids[sec], "project_id": projects[title]["_id"], "filename": filename,
            "stored_name": stored, "size": len(data), "uploaded_by": projects[title]["student_id"],
            "uploaded_at": when, "late": when > sections[sec][2],
        })
    log.info("Demo data reset: %d groups, %d messages", len(GROUPS), len(CHAT))
