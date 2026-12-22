import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import close_mongo, connect_mongo, db
from .demo import ensure_demo_data
from .realtime import hub
from .redis_client import close_redis, connect_redis
from .routers import auth, demo, notifications, projects, sections, teachers, ws
from .seed import seed_teachers

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


_started = False
_start_lock = asyncio.Lock()
_demo_checked_at: float | None = None  # None: not checked yet in this process


async def startup() -> None:
    """Connect and seed once per process. Runs from the lifespan hook on a normal server,
    and lazily from the first request on serverless hosts that may skip lifespan events."""
    global _started
    if _started:
        return
    async with _start_lock:
        if _started:
            return
        await connect_mongo()
        await connect_redis()
        if not await db().users.find_one({"role": "teacher"}):
            n = await seed_teachers()
            logging.getLogger("fyp").info("Seeded %d teachers from seed/teachers.json", n)
        hub.start()
        _started = True


async def refresh_demo_if_due() -> None:
    """In demo mode, check at most every few minutes whether the sample data is due a reset."""
    global _demo_checked_at
    if get_settings().demo_mode and (_demo_checked_at is None or time.monotonic() - _demo_checked_at > 300):
        _demo_checked_at = time.monotonic()
        await ensure_demo_data()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await startup()
    await refresh_demo_if_due()
    yield
    await hub.stop()
    await close_redis()
    await close_mongo()


app = FastAPI(title="FYP Management System", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().client_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def ensure_started(request: Request, call_next):
    await startup()
    await refresh_demo_if_due()
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(_req: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", [])[1:])
    msg = str(first.get("msg", "Invalid input")).removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"detail": f"{field}: {msg}" if field else msg})


@app.get("/api/health")
async def health():
    return {"ok": True}


for module in (auth, demo, teachers, projects, sections, notifications, ws):
    app.include_router(module.router)
