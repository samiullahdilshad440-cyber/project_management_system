from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, WebSocket

from .config import get_settings
from .db import db, oid

COOKIE = "token"


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str | None) -> bool:
    return bool(hashed) and bcrypt.checkpw(plain.encode(), hashed.encode())


def sign_token(user_id: str, lifetime: timedelta | None = None) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + (lifetime or timedelta(days=s.jwt_days))
    return jwt.encode({"sub": user_id, "exp": exp}, s.jwt_secret, algorithm="HS256")


def sign_ws_ticket(user_id: str) -> str:
    """A 60-second token for opening a WebSocket on another origin, where the
    session cookie is not sent (e.g. frontend on Vercel, API on Render)."""
    return sign_token(user_id, timedelta(seconds=60))


def set_auth_cookie(resp: Response, user_id: str) -> None:
    s = get_settings()
    resp.set_cookie(
        COOKIE,
        sign_token(user_id),
        httponly=True,
        secure=s.production,
        samesite="none" if s.production else "lax",
        max_age=s.jwt_days * 86400,
        path="/",
    )


def clear_auth_cookie(resp: Response) -> None:
    s = get_settings()
    resp.delete_cookie(COOKIE, path="/", secure=s.production, samesite="none" if s.production else "lax")


async def user_from_token(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return await db().users.find_one({"_id": oid(payload["sub"])})


async def current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE)
    auth = request.headers.get("authorization", "")
    if not token and auth.lower().startswith("bearer "):
        token = auth[7:]
    user = await user_from_token(token)
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


async def ws_user(ws: WebSocket) -> dict | None:
    return await user_from_token(ws.cookies.get(COOKIE) or ws.query_params.get("token"))


def require_role(role: str):
    async def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] != role:
            raise HTTPException(403, f"Only {role}s can do this")
        return user

    return dep


def public_user(u: dict) -> dict:
    return {
        "id": str(u["_id"]),
        "name": u["name"],
        "email": u["email"],
        "avatar": u.get("avatar"),
        "role": u["role"],
        "department": u.get("department"),
        "designation": u.get("designation"),
    }
