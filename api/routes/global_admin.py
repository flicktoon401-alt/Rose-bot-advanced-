import time
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.auth import User, owner
from api.routes.broadcast import Broadcast
from bot import config, db

start = time.monotonic()
router = APIRouter(dependencies=[Depends(owner)])


@router.get("/global")
async def global_data(request: Request):
    return {
        **await db.rpc("global_stats"),
        "uptime": int(time.monotonic() - start),
        "polling": getattr(request.app.state, "polling", lambda: False)(),
        "ai": bool(config.GEMINI),
        "errors": await db.get("errors", order="created_at.desc", limit=100),
    }


async def pagination(page: int = Query(0, ge=0, le=1000000)):
    return {"offset": page * 25, "limit": 26}


@router.get("/owner/users")
async def directory(
    scope: Literal["members", "bot_users"] = "members",
    q: str = Query("", max_length=80),
    page: dict = Depends(pagination),
):
    term = q.strip().removeprefix("@")
    query = {}
    if term.isdecimal():
        if int(term) > 2**63 - 1:
            raise ValueError("Invalid Telegram ID.")
        query["user_id"] = f"eq.{int(term)}"
    elif term:
        # Only build PostgREST expressions from single, literal search terms.
        if any(not (c.isalnum() or c in " _-") for c in term):
            raise ValueError("Use letters, numbers, spaces, underscores or hyphens.")
        pattern = "ilike.*" + term.replace("_", r"\_") + "*"
        if scope == "members":
            query["or"] = f"(name.{pattern},username.{pattern})"
        else:
            query["name"] = pattern
    order = "user_id,chat_id" if scope == "members" else "created_at.desc,user_id"
    return await db.get(scope, order=order, **query, **page)


@router.get("/owner/log")
async def audit(
    chat_id: int | None = None,
    user_id: int | None = None,
    source: Literal["bot", "web"] | None = None,
    action: str | None = Query(None, pattern=r"^[\w -]{1,64}$"),
    page: dict = Depends(pagination),
):
    filters = dict(chat_id=chat_id, user_id=user_id, source=source, action=action)
    return await db.get(
        "mod_log",
        order="created_at.desc,id",
        **page,
        **db.eq(**{k: v for k, v in filters.items() if v is not None}),
    )


class Announcement(Broadcast):
    target: Literal["users", "groups"]


@router.get("/owner/broadcasts")
async def history():
    return await db.get("broadcasts", chat_id="is.null", order="due.desc", limit=100)


@router.post("/owner/broadcasts")
async def announce(data: Announcement, user: User = Depends(owner)):
    if not data.body.strip() and not data.media:
        raise ValueError("Add a message or media.")
    if data.media and data.media.kind != "sticker" and len(data.body) > 1024:
        raise ValueError("Keep media captions within 1,024 characters.")
    row = await db.put(
        "broadcasts", chat_id=None, admin_id=user.id, **data.model_dump(mode="json")
    )
    await db.log(None, user.actor, "global_broadcast", reason=data.target, source="web")
    return row


@router.delete("/owner/broadcasts/{job}")
async def cancel(job: UUID, user: User = Depends(owner)):
    removed = await db.request(
        "DELETE",
        "broadcasts",
        id=f"eq.{job}",
        chat_id="is.null",
        complete="eq.false",
        due="gt." + db.now().isoformat(),
    )
    if not removed:
        raise HTTPException(409, "Only upcoming broadcasts can be cancelled.")
    await db.log(None, user.actor, "cancel_broadcast", reason=str(job), source="web")
    return {"message": "Broadcast cancelled"}


@router.post("/owner/sign-out-others")
async def revoke(user: User = Depends(owner)):
    await db.request(
        "DELETE", "panel_sessions", user_id=f"eq.{user.id}", id=f"neq.{user.sid}"
    )
    await db.log(None, user.actor, "end_other_sessions", source="web")
    return {"message": "Signed out of all other owner sessions"}
