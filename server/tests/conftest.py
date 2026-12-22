"""Test setup: the real FastAPI app with an in-memory MongoDB (mongomock-motor) and an
in-process Redis (fakeredis), so the tests need no database servers."""

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient, AsyncMongoMockCollection

from app import config, db as db_module, main, seed
from app.security import sign_token


@pytest.fixture
def client(monkeypatch, tmp_path):
    yield from _client(monkeypatch, tmp_path, {})


@pytest.fixture
def demo_client(monkeypatch, tmp_path):
    yield from _client(monkeypatch, tmp_path, {"DEMO_MODE": "true", "MONGO_DB": "fyp_test_demo"})


@pytest.fixture
def mongo_files_client(monkeypatch, tmp_path):
    yield from _client(monkeypatch, tmp_path, {"UPLOAD_STORAGE": "mongo"})


def _client(monkeypatch, tmp_path, extra_env):
    for key, value in {
        "MONGO_URI": "mongodb://test",
        "MONGO_DB": "fyp_test",
        "REDIS_URL": "",  # empty -> fakeredis
        "JWT_SECRET": "test-secret-that-is-long-enough-for-hs256-signing",
        "CLIENT_URL": "http://testserver",
        "PRODUCTION": "false",
        "UPLOAD_DIR": str(tmp_path / "uploads"),
        "GOOGLE_CLIENT_ID": "",
        "DEMO_MODE": "false",
        **extra_env,
    }.items():
        monkeypatch.setenv(key, value)
    config.get_settings.cache_clear()
    monkeypatch.setattr(db_module, "AsyncMongoClient", AsyncMongoMockClient)
    monkeypatch.setattr(seed, "SEED_FILE", config.BASE_DIR / "seed" / "teachers.json")

    async def _noop():
        return None

    monkeypatch.setattr(main, "close_mongo", _noop)  # the mock client's close() is not awaitable

    # PyMongo's async driver returns aggregate() as a coroutine that resolves to a cursor;
    # the Motor-style mock returns the cursor directly. Make the mock match the real driver.
    original_aggregate = AsyncMongoMockCollection.aggregate

    async def aggregate(self, *args, **kwargs):
        return original_aggregate(self, *args, **kwargs)

    monkeypatch.setattr(AsyncMongoMockCollection, "aggregate", aggregate)

    # Each test gets a fresh app start (new in-memory database).
    monkeypatch.setattr(main, "_started", False)
    monkeypatch.setattr(main, "_demo_checked_at", None)

    with TestClient(main.app) as c:
        yield c
    config.get_settings.cache_clear()


def bearer(user_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(user_id)}"}


@pytest.fixture
def make_student(client):
    """Register a student and return (user, auth headers)."""

    def _make(email: str = "ali@students.example.com", name: str = "Ali Raza"):
        res = client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
        assert res.status_code == 201, res.text
        client.cookies.clear()  # act through explicit Bearer headers, not the last login cookie
        user = res.json()
        return user, bearer(user["id"])

    return _make


@pytest.fixture
def cs_teachers(client, make_student):
    """Supervisor and co-supervisor cards for the Computer Science department."""
    _, headers = make_student("lookup@students.example.com", "Lookup User")
    res = client.get("/api/teachers", params={"department": "Computer Science"}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def project_body(supervisor_id: str, co_supervisor_id: str | None = None, **overrides) -> dict:
    body = {
        "leader": {"name": "Ali Raza", "reg_no": "FA23-BCS-001"},
        "members": [{"name": "Sara Khan", "reg_no": "FA23-BCS-002"}],
        "department": "Computer Science",
        "supervisor_id": supervisor_id,
        "co_supervisor_id": co_supervisor_id,
        "title": "Smart attendance with face recognition",
        "description": "A web app that marks attendance from a classroom camera feed.",
    }
    body.update(overrides)
    return body
