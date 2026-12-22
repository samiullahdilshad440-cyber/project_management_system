import secrets
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field

from ..config import get_settings
from ..db import db
from ..demo import DEMO_EMAILS
from ..redis_client import r
from ..security import (
    clear_auth_cookie,
    current_user,
    hash_password,
    public_user,
    set_auth_cookie,
    sign_ws_ticket,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


@router.post("/register", status_code=201)
async def register(body: RegisterIn, resp: Response):
    email = body.email.lower()
    existing = await db().users.find_one({"email": email})
    if existing:
        if existing["role"] == "teacher":
            raise HTTPException(409, "This email belongs to a teacher. Teachers sign in with Google.")
        raise HTTPException(409, "Email already registered")
    doc = {
        "name": body.name.strip(),
        "email": email,
        "password_hash": hash_password(body.password),
        "role": "student",
        "created_at": datetime.now(timezone.utc),
    }
    doc["_id"] = (await db().users.insert_one(doc)).inserted_id
    set_auth_cookie(resp, str(doc["_id"]))
    return public_user(doc)


@router.post("/login")
async def login(body: LoginIn, resp: Response):
    s = get_settings()
    email = body.email.lower()
    # Brute-force protection: count failed attempts per email in Redis with an expiry.
    fail_key = f"login_fail:{email}"
    if s.demo_mode and email in DEMO_EMAILS:
        fail_key = None
    if fail_key and int(await r().get(fail_key) or 0) >= s.login_max_attempts:
        raise HTTPException(429, f"Too many failed attempts. Try again in {s.login_lockout_minutes} minutes.")

    user = await db().users.find_one({"email": email})
    if user and user["role"] == "teacher" and not user.get("password_hash"):
        raise HTTPException(401, "Teachers sign in with their Google account.")
    if not user or not verify_password(body.password, user.get("password_hash")):
        if fail_key and await r().incr(fail_key) == 1:
            await r().expire(fail_key, s.login_lockout_minutes * 60)
        raise HTTPException(401, "Invalid credentials")
    if fail_key:
        await r().delete(fail_key)
    set_auth_cookie(resp, str(user["_id"]))
    return public_user(user)


@router.get("/me")
async def me(user: dict = Depends(current_user)):
    return public_user(user)


@router.get("/ws-ticket")
async def ws_ticket(user: dict = Depends(current_user)):
    return {"token": sign_ws_ticket(str(user["_id"]))}


@router.post("/logout")
async def logout(resp: Response):
    clear_auth_cookie(resp)
    return {"message": "Logged out"}


@router.get("/google")
async def google_start():
    s = get_settings()
    if not s.google_client_id:
        raise HTTPException(500, "Google login is not configured (GOOGLE_CLIENT_ID missing)")
    state = secrets.token_urlsafe(24)
    await r().set(f"oauth_state:{state}", "1", ex=600)
    params = {
        "client_id": s.google_client_id,
        "redirect_uri": s.google_callback_url,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return RedirectResponse(f"{GOOGLE_AUTH}?{urlencode(params)}")


@router.get("/callback/google")
async def google_callback(code: str = "", state: str = "", error: str = ""):
    s = get_settings()
    fail = RedirectResponse(f"{s.client_url}/login?error=google")
    if error or not code or not state or not await r().getdel(f"oauth_state:{state}"):
        return fail

    async with httpx.AsyncClient(timeout=15) as client:
        tok = await client.post(
            GOOGLE_TOKEN,
            data={
                "code": code,
                "client_id": s.google_client_id,
                "client_secret": s.google_client_secret,
                "redirect_uri": s.google_callback_url,
                "grant_type": "authorization_code",
            },
        )
        if tok.status_code != 200:
            return fail
        info = await client.get(
            GOOGLE_USERINFO, headers={"Authorization": f"Bearer {tok.json()['access_token']}"}
        )
    if info.status_code != 200:
        return fail
    profile = info.json()
    if not profile.get("email_verified"):
        return fail

    email = profile["email"].lower()
    users = db().users
    user = await users.find_one({"email": email})
    if user:
        # Existing account. A teacher is recognised purely by the saved email in the
        # teacher directory, so the role is never taken from Google.
        await users.update_one(
            {"_id": user["_id"]},
            {"$set": {"google_id": profile["sub"], "avatar": user.get("avatar") or profile.get("picture")}},
        )
    else:
        doc = {
            "name": profile.get("name") or email.split("@")[0],
            "email": email,
            "google_id": profile["sub"],
            "avatar": profile.get("picture"),
            "role": "student",
            "created_at": datetime.now(timezone.utc),
        }
        doc["_id"] = (await users.insert_one(doc)).inserted_id
        user = doc

    resp = RedirectResponse(f"{s.client_url}/dashboard")
    set_auth_cookie(resp, str(user["_id"]))
    return resp
