import hashlib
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

    @property
    def actor(self):
        return self.id, self.name


async def session(request: Request):
    try:
        d = jwt.decode(
            request.cookies.get("session", ""),
            config.SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "jti", "name"]},
        )
        if await db.one("panel_sessions", id=d["jti"], user_id=int(d["sub"])):
            return User(int(d["sub"]), d["name"], d["jti"])
    except jwt.PyJWTError:
        pass
    raise HTTPException(401, "Log in with Telegram.")


async def owner(user: User = Depends(session)):
    if user.id != config.OWNER:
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
    exp = t.after(43200)
    sid = db.uid()
    u = int(data["id"])
    await db.put("panel_sessions", id=sid, user_id=u, expires_at=exp.isoformat())
    token = jwt.encode(
        dict(sub=str(u), name=str(data["first_name"])[:100], exp=exp, jti=sid),
        config.SECRET,
        algorithm="HS256",
    )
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
