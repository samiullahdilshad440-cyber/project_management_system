# FYP Portal API (FastAPI + MongoDB + Redis + WebSockets)

## Run locally

```bash
cd server
python3 -m venv .venv            # or: python3 -m venv --without-pip .venv && pip --python .venv/bin/python install -r requirements.txt
.venv/bin/pip install -r requirements.txt
cp .env.example .env             # fill in Mongo URI, Google keys, JWT secret
.venv/bin/uvicorn app.main:app --reload --port 5000
```

Then in another terminal:

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173, /api is proxied to :5000
```

Redis: run one with `docker run -p 6379:6379 redis:7` (or install `redis-server`).
If Redis is not reachable, the API logs a warning and uses an in-memory copy, which
is fine for a single dev process but not for several workers.

## Teachers

The teacher list lives in `seed/teachers.json` (name, Gmail, department, designation,
`can_supervise`, `can_co_supervise`, `max_groups`). It is loaded automatically the first
time the API starts with no teachers; after editing it, run:

```bash
.venv/bin/python -m app.seed
```

When someone signs in with Google, their Gmail address is looked up in that list:
a match signs them in as a **teacher**, anyone else becomes a **student**.
The sample file uses placeholder `@example.com` addresses; replace them with the
real Gmail addresses of your faculty.

Changing a teacher's email in the file and rerunning the seed updates that same teacher
(matched by name + department), so their groups, upload sections, chats and notifications
stay with them. If an older run left a duplicate behind, the seed merges it into the
teacher in the file. Teachers in the database but missing from the file are listed as a
warning, not deleted.

Departments: Computer Science, Artificial Intelligence, Software Engineering,
Civil Engineering, Mechanical Engineering, Machine Learning (see `app/config.py`).

## Google OAuth

Add `http://localhost:5000/api/auth/callback/google` (or your deployed equivalent,
the value of `GOOGLE_CALLBACK_URL`) to *Authorized redirect URIs* in Google Cloud Console.

## What Redis does

| Key / channel        | Purpose                                                   |
|----------------------|-----------------------------------------------------------|
| `fyp:events`         | Pub/sub fan-out of chat + notification events to every API worker's WebSockets |
| `online:<user_id>`   | Presence (green dot next to supervisors / students)       |
| `oauth_state:<state>`| One-time Google OAuth CSRF state, 10 min TTL              |
| `directory:<dept>`   | 60 s cache of the supervisor list per department          |

## API overview

- `POST /api/auth/register|login|logout`, `GET /api/auth/me`, `GET /api/auth/google`
- `GET /api/departments`, `GET /api/teachers?department=…`
- Student: `GET|PUT /api/projects/mine`, `POST /api/projects`, `POST /api/sections/{id}/submit`
- Teacher: `GET /api/projects`, `POST /api/projects/{id}/review`, `POST|GET|DELETE /api/sections…`
- Shared: `GET /api/projects/{id}`, `GET|POST /api/projects/{id}/messages`, `GET /api/notifications`
- WebSocket: `/api/ws` — send `{"type":"chat.send","project_id","text"}` / `{"type":"chat.typing","project_id"}`;
  receive `chat.message`, `chat.typing`, `notification`.
