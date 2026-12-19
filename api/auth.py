import hashlib
import json
from urllib.parse import parse_qsl

from aiogram.utils.web_app import check_webapp_signature
from pydantic import BaseModel, Field
import hmac
import time
from dataclasses import dataclass
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from bot import config, db, utils as t
from bot.handlers.pm_panel import groups

router = APIRouter()


def verify(data, token, at=None):
    fields = {
        "id",
        "first_name",
        "last_name",
        "username",
        "photo_url",
        "auth_date",
        "hash",
    }
    if (
        not token
        or set(data) - fields
        or any(not isinstance(v, (str, int)) or "\n" in str(v) for v in data.values())
        or not {"id", "auth_date", "hash", "first_name"} <= data.keys()
    ):
        return False
    try:
        if (
            not -30 <= (at or time.time()) - int(data["auth_date"]) <= 300
            or int(data["id"]) <= 0
        ):
            return False
        payload = "\n".join(f"{k}={data[k]}" for k in sorted(data) if k != "hash")
        digest = hmac.new(
            hashlib.sha256(token.encode()).digest(), payload.encode(), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(digest, data["hash"])
    except (TypeError, ValueError):
        return False


@dataclass
class User:
    id: int
    name: str
    sid: str
    role: str = ""
    mini: bool = False

    @property
    def actor(self):
        return self.id, self.name


async def session(request: Request):
    try:
        header = request.headers.get("authorization")
        token = (
            header.removeprefix("Bearer ")
            if header
            else request.cookies.get("session", "")
        )
        d = jwt.decode(
            token,
            config.SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "jti", "name"]},
        )
        if await db.one("panel_sessions", id=d["jti"], user_id=int(d["sub"])):
            return User(int(d["sub"]), d["name"], d["jti"], mini=d.get("mini", False))
    except jwt.PyJWTError:
        pass
    raise HTTPException(401, "Log in with Telegram.")


async def owner(user: User = Depends(session)):
    if user.id != config.OWNER or user.mini:
        raise HTTPException(403, "Owner access required.")
    return user


async def member(c: int, request: Request, user: User = Depends(session)):
    if c >= 0 or not await db.one("groups", chat_id=c, active=True):
        raise HTTPException(404, "Unknown group.")
    try:
        user.role = await t.role(c, user.id, web=True, fresh=request.method != "GET")
    except (t.TelegramForbiddenError, t.TelegramBadRequest):
        user.role = None
    if not user.role:
        raise HTTPException(403, "Telegram administrator access required.")
    return user


async def admin(user: User = Depends(member)):
    if user.role == "moderator":
        raise HTTPException(403, "Full administrator required.")
    return user


@router.get("/auth/bot")
async def username():
    return {"username": (await t.bot.me()).username}


@router.post("/auth/login")
async def login(data: dict, response: Response):
    if not verify(data, config.TOKEN):
        raise HTTPException(401, "Invalid or expired Telegram login.")
    token = await issue_session(data)
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=43200,
        path="/",
    )
    return {"ok": True}


class Launch(BaseModel):
    init_data: str = Field(min_length=1, max_length=16384)


def telegram_user(raw, token, at=None):
    try:
        pairs = parse_qsl(
            raw, strict_parsing=True, keep_blank_values=True, max_num_fields=32
        )
        data = dict(pairs)
        if (
            not token
            or len(pairs) != len(data)
            or any(not k.isidentifier() or not v or "\n" in v for k, v in pairs)
            or not check_webapp_signature(token, raw)
            or not -30
            <= (at if at is not None else time.time()) - int(data["auth_date"])
            <= 300
        ):
            return None
        user = json.loads(data["user"])
        if (
            not isinstance(user, dict)
            or type(user.get("id")) is not int
            or not 0 < user["id"] < 2**53
            or not isinstance(user.get("first_name"), str)
            or not user["first_name"].strip()
            or user.get("is_bot")
        ):
            return None
        return user
    except (ValueError, TypeError, KeyError, RecursionError):
        return None


@router.post("/auth/mini")
async def mini_login(launch: Launch):
    user = telegram_user(launch.init_data, config.TOKEN)
    if not user:
        raise HTTPException(401, "Close this window and open Yuki again from Telegram.")
    # Telegram Web can block third-party cookies. Keep this token in memory only.
    return {"token": await issue_session(user, mini=True)}


async def issue_session(data, mini=False):
    exp = t.after(43200)
    sid = db.uid()
    u = int(data["id"])
    await db.put("panel_sessions", id=sid, user_id=u, expires_at=exp.isoformat())
    token = jwt.encode(
        dict(
            sub=str(u), name=str(data["first_name"])[:100], exp=exp, jti=sid, mini=mini
        ),
        config.SECRET,
        algorithm="HS256",
    )
    return token


@router.post("/auth/logout")
async def logout(response: Response, user: User = Depends(session)):
    await db.remove("panel_sessions", id=user.sid)
    response.delete_cookie("session", secure=True, httponly=True)
    return {"ok": True}


@router.get("/me")
async def me(user: User = Depends(session)):
    return dict(
        name=user.name, owner=user.id == config.OWNER, groups=await groups(user.id)
    )
