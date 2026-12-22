# FYP Portal: Final Year Project Management System

[![CI](https://github.com/samiullahdilshad440-cyber/project_management_system/actions/workflows/ci.yml/badge.svg)](https://github.com/samiullahdilshad440-cyber/project_management_system/actions/workflows/ci.yml)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-pub%2Fsub-DC382D?logo=redis&logoColor=white)
![WebSockets](https://img.shields.io/badge/WebSockets-real--time-black)

A full-stack web app that moves a university's Final Year Project (FYP) process online.
Students register their group and pick a supervisor. Supervisors review proposals, chat with
their groups in real time and collect every report through deadline-tracked upload slots.

I built it as my final project during my MERN-stack internship at **Nexen Labz** (Aug–Oct 2026).
The backend was then rewritten from Express to **FastAPI**, with Redis pub/sub so the
real-time features work across several server processes.

**Live demo:** [project-management-system-beta-sand.vercel.app](https://project-management-system-beta-sand.vercel.app).
On the login page, pick **Try as teacher** or **Try as student** to sign in with sample data.
The demo data resets every 6 hours, so feel free to click around.

![Teacher dashboard](docs/screenshots/teacher-dashboard.png)

## The problem

At most universities the FYP process runs on paper forms, WhatsApp groups and email:

- students do not know which supervisors still have free slots;
- proposal feedback gets lost in chat threads;
- teachers chase every group for every report by hand.

The portal puts the whole process in one place and enforces the department's rules in the API.

## Features

**Students**
- Register a group (leader plus up to 3 members). Duplicate registration numbers are rejected.
- Pick a supervisor and a co-supervisor. The list is filtered by department and shows each teacher's free capacity.
- Edit and resubmit the proposal after "changes requested" feedback.
- Upload reports into the slots their supervisors open. Re-uploading replaces the old file.

**Teachers**
- Sign in with Google. The role is decided by the server from the department's teacher list, never by the client.
- Dashboard of every group they supervise or co-supervise, filtered by review status.
- Approve, request changes or reject a proposal, with written feedback. Only the main supervisor can review.
- Open upload slots ("Proposal", "Mid-term report"…) with a deadline and allowed file types. Late submissions are flagged automatically.

**Both sides**
- **Real-time chat** per project over WebSockets, with typing indicators, online presence, auto-reconnect with exponential backoff and an HTTP fallback.
- **Live notification bell** for new groups, reviews, messages and uploads.

| Project chat | Reports and deadlines |
|---|---|
| ![Chat](docs/screenshots/project-chat.png) | ![Reports](docs/screenshots/project-files.png) |

| Student view | Sign in |
|---|---|
| ![Student dashboard](docs/screenshots/student-dashboard.png) | ![Login](docs/screenshots/login.png) |

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI["React 19 + Vite<br/>Tailwind · GSAP"]
    end
    subgraph API["FastAPI (async, one or more workers)"]
        REST["REST routers<br/>auth · projects · sections · notifications"]
        WS["WebSocket hub<br/>/api/ws"]
    end
    UI -- "HTTPS + httpOnly JWT cookie" --> REST
    UI <-- "WebSocket" --> WS
    REST --> Mongo[("MongoDB<br/>users · projects · messages<br/>sections · submissions · notifications")]
    REST -- "publish event" --> Redis[("Redis")]
    Redis -- "pub/sub fan-out" --> WS
    WS -- "presence counters" --> Redis
    REST -- "OAuth 2.0 code flow" --> Google["Google Sign-In"]
```

**How a chat message travels:** the REST or WebSocket handler saves the message in MongoDB.
It then publishes one event to the Redis channel `fyp:events`. Every API worker listens on that
channel and delivers the event to the sockets it holds. With several workers behind a load
balancer, a student on worker A still reaches a teacher on worker B.

| Redis key / channel | Purpose |
|---|---|
| `fyp:events` | Pub/sub fan-out of chat and notification events to every worker |
| `online:<user_id>` | Online presence (counts open tabs) |
| `oauth_state:<state>` | One-time Google OAuth CSRF state, 10-minute TTL |
| `directory:<dept>` | 60-second cache of the supervisor list, cleared when a group registers |
| `login_fail:<email>` | Failed password attempts, for the 15-minute login lockout |

## Security

- Passwords are hashed with **bcrypt**. Sessions are **JWTs in httpOnly cookies** (`Secure` and `SameSite=None` in production).
- The Google OAuth **state** is stored in Redis and used exactly once, which protects against CSRF. Only verified Google emails are accepted.
- **Role-based access** sits in FastAPI dependencies. Every project, chat and file request checks that the user takes part in that project. Other users get a 404, so the API does not reveal which IDs exist.
- **Uploads**: an extension allow-list per slot, a 20 MB size limit enforced while streaming, and random server-side file names (no path traversal).
- **Brute-force protection**: 5 failed logins per email lock that email out for 15 minutes.
- The server **refuses to start in production** with the default or a short `JWT_SECRET`.
- Secrets live in `.env` (git-ignored). `server/.env.example` documents every variable.

## Tests and CI

`server/tests` holds **26 API tests** that run the real FastAPI app against an in-memory MongoDB
(mongomock) and Redis (fakeredis), so no database server is needed. They cover:

- registration, login and the login lockout;
- the production secret check;
- the teacher directory rules and group registration validation;
- who may review a proposal, and that students cannot see other groups;
- chat over REST and over a live WebSocket;
- upload type checks and download access control;
- uploads stored in MongoDB (the serverless mode) and the demo data reset rules.

GitHub Actions runs the backend tests, the frontend ESLint check and the production build on every push.

```bash
cd server && pip install -r requirements-dev.txt && pytest -q
```

## Run it locally

You need Python 3.12+, Node 20+ and MongoDB (local or Atlas). Redis is optional: without it the
API falls back to an in-memory copy, which is fine for a single dev process.

```bash
# 1. Backend
cd server
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # set MONGO_URI, JWT_SECRET, Google OAuth keys
.venv/bin/uvicorn app.main:app --reload --port 5000

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173, /api is proxied to :5000
```

Teachers come from `server/seed/teachers.json`, which uses placeholder `@example.com` addresses.
To use real ones, copy it to `server/seed/teachers.local.json` (git-ignored), put in the faculty's
Gmail addresses, and run `.venv/bin/python -m app.seed`. See [server/README.md](server/README.md)
for the full API reference and the Google OAuth setup.

## Project structure

```
├── frontend/                 React 19 + Vite + Tailwind v4 + GSAP
│   └── src/
│       ├── context/          AuthContext, RealtimeContext (WebSocket + reconnect)
│       ├── pages/            Login, StudentDashboard, TeacherDashboard, ProjectDetail
│       └── components/       Chat, ProjectForm, SectionFiles, NotificationBell, …
├── server/                   FastAPI + PyMongo (async) + Redis
│   ├── app/
│   │   ├── routers/          auth, teachers, projects, sections, notifications, ws
│   │   ├── realtime.py       WebSocket hub over Redis pub/sub
│   │   ├── security.py       JWT, bcrypt, role dependencies
│   │   └── seed.py           Teacher directory loader
│   └── tests/                API tests (pytest)
└── .github/workflows/ci.yml  Tests, lint and build on every push
```

## Deployment

The public demo runs on Vercel's free plan with two projects from this repo:

| Project | Folder | Notes |
| --- | --- | --- |
| Frontend | `frontend` | Static Vite build. `vercel.json` forwards `/api/*` to the backend, so the login cookie stays on one site. |
| Backend | `server` | FastAPI as a Python serverless function (`index.py`). Data lives in MongoDB Atlas. |

Serverless functions can't hold WebSockets open or keep files on disk, so the demo turns on
three switches that a normal server doesn't need:

- `VITE_REALTIME=poll`: chat and notifications refresh every few seconds instead of using a socket.
- `UPLOAD_STORAGE=mongo`: uploaded files are stored in MongoDB rather than on disk (4 MB limit on Vercel).
- `DEMO_MODE=true`: fills a database whose name ends in `_demo` with sample data and refreshes it every 6 hours.

Run on an ordinary server (`uvicorn app.main:app`), the app keeps its WebSockets, Redis pub/sub and disk uploads.

## Roadmap

- Host the API on a server with WebSocket support and Redis Cloud, so the public demo uses live sockets instead of polling.
- Move uploads to object storage (S3 / Cloudflare R2) so the API servers stay stateless.
- Admin screen for managing the teacher directory, instead of the JSON seed file.
- Email reminders before upload deadlines.

## Author

**Sami Khan**: final-year BS Computer Science, COMSATS University Islamabad (Sahiwal Campus).
GitHub: [@samiullahdilshad440-cyber](https://github.com/samiullahdilshad440-cyber)
