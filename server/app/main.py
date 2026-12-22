import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import close_mongo, connect_mongo, db
from .demo import reset_demo_data
from .realtime import hub
from .redis_client import close_redis, connect_redis
from .routers import auth, demo, notifications, projects, sections, teachers, ws
from .seed import seed_teachers

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await connect_mongo()
    await connect_redis()
    if not await db().users.find_one({"role": "teacher"}):
        n = await seed_teachers()
        logging.getLogger("fyp").info("Seeded %d teachers from seed/teachers.json", n)
    if get_settings().demo_mode:
        await reset_demo_data()
    hub.start()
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
