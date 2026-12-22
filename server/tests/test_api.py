"""End-to-end API tests for the main FYP flows and their access rules."""

import pytest

from app import config
from conftest import bearer, project_body


# ---------- auth ----------

def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_register_login_and_me(client, make_student):
    user, headers = make_student()
    assert user["role"] == "student"
    assert client.get("/api/auth/me", headers=headers).json()["email"] == "ali@students.example.com"

    ok = client.post("/api/auth/login", json={"email": "ALI@students.example.com", "password": "secret123"})
    assert ok.status_code == 200
    assert "token" in ok.cookies  # httpOnly auth cookie


def test_requests_without_a_token_are_rejected(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/projects/mine").status_code == 401


def test_duplicate_registration_is_rejected(client, make_student):
    make_student()
    again = client.post("/api/auth/register",
                        json={"name": "Ali Raza", "email": "ali@students.example.com", "password": "secret123"})
    assert again.status_code == 409


def test_teacher_emails_cannot_be_registered_as_students(client):
    res = client.post("/api/auth/register",
                      json={"name": "Imposter", "email": "imran.qureshi.cs@example.com", "password": "secret123"})
    assert res.status_code == 409
    assert "teacher" in res.json()["detail"].lower()


def test_login_is_rate_limited_after_repeated_failures(client, make_student):
    make_student()
    limit = config.get_settings().login_max_attempts
    for _ in range(limit):
        bad = client.post("/api/auth/login", json={"email": "ali@students.example.com", "password": "wrong-pass"})
        assert bad.status_code == 401
    # Even the right password is refused during the cool-down.
    locked = client.post("/api/auth/login", json={"email": "ali@students.example.com", "password": "secret123"})
    assert locked.status_code == 429


def test_production_refuses_the_default_jwt_secret(monkeypatch):
    monkeypatch.setenv("PRODUCTION", "true")
    monkeypatch.setenv("JWT_SECRET", "change-me")
    with pytest.raises(ValueError):
        config.Settings()


# ---------- teacher directory ----------

def test_directory_lists_only_teachers_allowed_to_supervise(cs_teachers):
    supervisors = {t["name"] for t in cs_teachers["supervisors"]}
    co_supervisors = {t["name"] for t in cs_teachers["co_supervisors"]}
    assert "Ms. Sana Javed" not in supervisors  # can_supervise: false in the seed file
    assert "Ms. Sana Javed" in co_supervisors


# ---------- project registration and review ----------

def register_project(client, headers, cs_teachers, **overrides):
    sup = cs_teachers["supervisors"][0]["id"]
    co = next(t["id"] for t in cs_teachers["co_supervisors"] if t["id"] != sup)
    return client.post("/api/projects", json=project_body(sup, co, **overrides), headers=headers), sup, co


def test_student_registers_a_group_and_supervisor_is_notified(client, make_student, cs_teachers):
    _, headers = make_student()
    res, sup, _ = register_project(client, headers, cs_teachers)
    assert res.status_code == 201, res.text
    project = res.json()
    assert project["status"] == "pending"
    assert project["supervisor"]["id"] == sup

    notes = client.get("/api/notifications", headers=bearer(sup)).json()
    assert notes["unread"] == 1
    assert notes["items"][0]["title"] == "New FYP group request"


def test_a_student_can_register_only_one_project(client, make_student, cs_teachers):
    _, headers = make_student()
    first, _, _ = register_project(client, headers, cs_teachers)
    second, _, _ = register_project(client, headers, cs_teachers)
    assert first.status_code == 201
    assert second.status_code == 409


def test_duplicate_registration_numbers_are_rejected(client, make_student, cs_teachers):
    _, headers = make_student()
    res, _, _ = register_project(
        client, headers, cs_teachers, members=[{"name": "Copy Cat", "reg_no": "fa23-bcs-001"}]
    )
    assert res.status_code == 422


def test_supervisor_must_belong_to_the_chosen_department(client, make_student, cs_teachers):
    _, headers = make_student()
    res, _, _ = register_project(client, headers, cs_teachers, department="Civil Engineering")
    assert res.status_code == 400


def test_only_the_main_supervisor_can_review(client, make_student, cs_teachers):
    _, headers = make_student()
    created, sup, co = register_project(client, headers, cs_teachers)
    pid = created.json()["id"]

    by_co = client.post(f"/api/projects/{pid}/review", json={"status": "approved"}, headers=bearer(co))
    assert by_co.status_code == 403

    by_sup = client.post(f"/api/projects/{pid}/review",
                         json={"status": "changes_requested", "feedback": "Narrow the scope."},
                         headers=bearer(sup))
    assert by_sup.status_code == 200
    mine = client.get("/api/projects/mine", headers=headers).json()
    assert mine["status"] == "changes_requested"
    assert mine["feedback"] == "Narrow the scope."


def test_students_cannot_review_or_open_other_groups(client, make_student, cs_teachers):
    _, headers_a = make_student("a@students.example.com", "Student A")
    _, headers_b = make_student("b@students.example.com", "Student B")
    created, _, _ = register_project(client, headers_a, cs_teachers)
    pid = created.json()["id"]

    assert client.post(f"/api/projects/{pid}/review", json={"status": "approved"},
                       headers=headers_a).status_code == 403
    assert client.get(f"/api/projects/{pid}", headers=headers_b).status_code == 404
    assert client.get(f"/api/projects/{pid}/messages", headers=headers_b).status_code == 404


# ---------- chat ----------

def test_chat_messages_are_stored_and_notify_the_other_side(client, make_student, cs_teachers):
    _, headers = make_student()
    created, sup, _ = register_project(client, headers, cs_teachers)
    pid = created.json()["id"]

    sent = client.post(f"/api/projects/{pid}/messages", json={"text": "Can we meet on Monday?"}, headers=headers)
    assert sent.status_code == 201
    history = client.get(f"/api/projects/{pid}/messages", headers=bearer(sup)).json()
    assert [m["text"] for m in history] == ["Can we meet on Monday?"]
    titles = [n["title"] for n in client.get("/api/notifications", headers=bearer(sup)).json()["items"]]
    assert any(t.startswith("New message from") for t in titles)


def test_websocket_rejects_unauthenticated_clients(client):
    with client.websocket_connect("/api/ws") as ws:
        with pytest.raises(Exception):
            ws.receive_json()


def test_websocket_delivers_chat_in_real_time(client, make_student, cs_teachers):
    _, headers = make_student()
    created, sup, _ = register_project(client, headers, cs_teachers)
    pid = created.json()["id"]
    token = bearer(sup)["Authorization"].split()[1]

    with client.websocket_connect(f"/api/ws?token={token}") as ws:
        assert ws.receive_json()["type"] == "ready"
        client.post(f"/api/projects/{pid}/messages", json={"text": "Draft is uploaded"}, headers=headers)
        events = [ws.receive_json() for _ in range(2)]
    kinds = {e["type"] for e in events}
    assert kinds == {"chat.message", "notification"}
    msg = next(e for e in events if e["type"] == "chat.message")
    assert msg["message"]["text"] == "Draft is uploaded"


# ---------- upload sections ----------

def test_upload_section_flow_with_type_check_and_access_control(client, make_student, cs_teachers):
    _, headers = make_student()
    _, outsider = make_student("x@students.example.com", "Outsider")
    created, sup, _ = register_project(client, headers, cs_teachers)

    section = client.post("/api/sections", json={"title": "Proposal", "allowed_types": ["pdf"]},
                          headers=bearer(sup))
    assert section.status_code == 201
    sid = section.json()["id"]

    wrong = client.post(f"/api/sections/{sid}/submit", headers=headers,
                        files={"file": ("notes.exe", b"MZ", "application/octet-stream")})
    assert wrong.status_code == 400

    ok = client.post(f"/api/sections/{sid}/submit", headers=headers,
                     files={"file": ("proposal.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert ok.status_code == 201, ok.text
    sub_id = ok.json()["id"]
    assert ok.json()["late"] is False

    assert client.get(f"/api/submissions/{sub_id}/download", headers=bearer(sup)).content == b"%PDF-1.4 test"
    assert client.get(f"/api/submissions/{sub_id}/download", headers=outsider).status_code == 404

    tracker = client.get(f"/api/sections/{sid}/submissions", headers=bearer(sup)).json()
    assert tracker["rows"][0]["submission"]["filename"] == "proposal.pdf"


def test_students_cannot_create_upload_sections(client, make_student):
    _, headers = make_student()
    res = client.post("/api/sections", json={"title": "Proposal"}, headers=headers)
    assert res.status_code == 403


# ---------- public demo mode and cross-origin WebSocket ticket ----------

def test_demo_mode_is_off_by_default(client):
    assert client.get("/api/demo").json()["enabled"] is False


def test_demo_mode_refuses_a_database_not_named_demo(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("MONGO_DB", "fyp_portal")
    with pytest.raises(ValueError):
        config.Settings()


def test_demo_accounts_log_in_and_see_sample_data(demo_client):
    info = demo_client.get("/api/demo").json()
    assert info["enabled"]
    accounts = {a["role"]: a for a in info["accounts"]}

    teacher = demo_client.post("/api/auth/login", json={k: accounts["teacher"][k] for k in ("email", "password")})
    assert teacher.status_code == 200 and teacher.json()["role"] == "teacher"
    groups = demo_client.get("/api/projects").json()
    assert len(groups) == 4
    approved = next(g for g in groups if g["status"] == "approved")
    assert len(demo_client.get(f"/api/projects/{approved['id']}/messages").json()) == 5
    files = demo_client.get(f"/api/projects/{approved['id']}/sections").json()
    sub = next(s["submission"] for s in files if s["submission"])
    pdf = demo_client.get(f"/api/submissions/{sub['id']}/download")
    assert pdf.content.startswith(b"%PDF")

    demo_client.cookies.clear()
    student = demo_client.post("/api/auth/login", json={k: accounts["student"][k] for k in ("email", "password")})
    assert student.json()["role"] == "student"
    assert demo_client.get("/api/projects/mine").json()["status"] == "approved"


def test_demo_accounts_cannot_be_locked_out(demo_client):
    acc = next(a for a in demo_client.get("/api/demo").json()["accounts"] if a["role"] == "student")
    for _ in range(config.get_settings().login_max_attempts + 1):
        demo_client.post("/api/auth/login", json={"email": acc["email"], "password": "wrong-pass"})
    ok = demo_client.post("/api/auth/login", json={"email": acc["email"], "password": acc["password"]})
    assert ok.status_code == 200


def test_ws_ticket_opens_a_websocket_without_the_cookie(client, make_student):
    _, headers = make_student()
    ticket = client.get("/api/auth/ws-ticket", headers=headers).json()["token"]
    with client.websocket_connect(f"/api/ws?token={ticket}") as ws:
        assert ws.receive_json()["type"] == "ready"


# ---------- serverless mode: files in MongoDB, demo reset rules ----------

def test_uploads_stored_in_mongodb(mongo_files_client, tmp_path):
    client = mongo_files_client
    res = client.post("/api/auth/register", json={"name": "Ali Raza", "email": "ali@students.example.com", "password": "secret123"})
    student = bearer(res.json()["id"])
    client.cookies.clear()
    teachers = client.get("/api/teachers", params={"department": "Computer Science"}, headers=student).json()
    created, sup, _ = register_project(client, student, teachers)
    sid = client.post("/api/sections", json={"title": "Proposal", "allowed_types": ["pdf"]}, headers=bearer(sup)).json()["id"]
    sub = client.post(f"/api/sections/{sid}/submit", headers=student,
                      files={"file": ("p.pdf", b"%PDF-1.4 mongo", "application/pdf")}).json()
    assert not (tmp_path / "uploads").exists()  # nothing written to disk
    got = client.get(f"/api/submissions/{sub['id']}/download", headers=bearer(sup))
    assert got.content == b"%PDF-1.4 mongo"
    assert 'filename="p.pdf"' in got.headers["content-disposition"]


def test_demo_reset_keeps_demo_account_ids_and_removes_visitor_data(demo_client):
    from app import demo
    from app.db import db

    acc = next(a for a in demo_client.get("/api/demo").json()["accounts"] if a["role"] == "student")
    before = demo_client.post("/api/auth/login", json={"email": acc["email"], "password": acc["password"]}).json()["id"]
    demo_client.cookies.clear()
    demo_client.post("/api/auth/register", json={"name": "Visitor", "email": "visitor@example.com", "password": "secret123"})
    demo_client.cookies.clear()

    portal = demo_client.portal  # run on the app's own event loop
    portal.call(demo.ensure_demo_data)  # data is fresh: nothing happens
    assert portal.call(lambda: db().users.find_one({"email": "visitor@example.com"})) is not None

    portal.call(demo.ensure_demo_data, True)  # forced reset
    assert portal.call(lambda: db().users.find_one({"email": "visitor@example.com"})) is None
    after = demo_client.post("/api/auth/login", json={"email": acc["email"], "password": acc["password"]}).json()["id"]
    assert after == before
    assert len(portal.call(lambda: db().projects.find({}).to_list())) == 4
