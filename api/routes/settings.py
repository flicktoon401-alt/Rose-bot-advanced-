from bot import premium
from fastapi import APIRouter, Depends, HTTPException
from bot import config, db, utils as t
from bot.handlers.commands import COMMANDS, backup, restore
from api.auth import member, admin, User

router = APIRouter(prefix="/groups/{c}")


@router.get("/settings")
async def read(c: int, user: User = Depends(member)):
    g = await db.group(c)
    return {
        **backup(g),
        "roles": g["group_roles"],
        "knowledge": (g["ai_knowledge"] or [{}])[0].get("body", ""),
        "schema": config.Settings.model_json_schema()["properties"],
        "commands": COMMANDS,
        "lock_types": config.LOCKS,
        "ai_available": bool(config.GEMINI),
    }


@router.patch("/settings")
async def write(c: int, data: dict, user: User = Depends(admin)):
    await premium.settings(user.id, data)
    await t.check_channel(data.get("log_channel"), user.id)
    s = await db.settings(c, data)
    await db.log(c, user.actor, "settings", reason=", ".join(data.keys()), source="web")
    return s


@router.post("/roles/{u}")
async def roles(c: int, u: int, role: str, user: User = Depends(admin)):
    if user.role != "owner":
        raise PermissionError("Group owner required.")
    await premium.require(user.id, "roles")
    if role == "remove":
        await db.remove("group_roles", chat_id=c, user_id=u)
    elif role in ("moderator", "admin"):
        await db.put("group_roles", chat_id=c, user_id=u, role=role)
    else:
        raise ValueError("Invalid role.")
    await db.log(c, user.actor, "role", u, role, "web")


@router.get("/backup")
async def export(c: int, user: User = Depends(admin)):
    await premium.require(user.id, "backup")
    await db.log(c, user.actor, "backup", source="web")
    return backup(await db.group(c))


@router.post("/backup")
async def upload(c: int, data: dict, user: User = Depends(admin)):
    await restore(c, data, user.id)
    await db.log(c, user.actor, "restore", source="web")


@router.delete("/reset")
async def reset(c: int, confirm: str, user: User = Depends(admin)):
    if user.role != "owner" or confirm != str(c):
        raise HTTPException(403, "Group owner and exact chat ID required.")
    async with db.locks["flush"]:
        await db.stats.flush()
        await db.rpc("reset_group", c=c)
        for key in list(db.stats.current):
            if key[0] == c:
                db.stats.current.pop(key)
    t.admins.pop(c, None)
    db.invalidate(c)
    await db.log(c, user.actor, "reset", source="web")


@router.get("/changes")
async def changes(c: int, user: User = Depends(member)):
    """Emit invalidations only. Settings are fetched through the authorized route."""
    import asyncio
    from fastapi.responses import StreamingResponse

    async def stream():
        event = asyncio.Event()
        db.subscribers[c].add(event)
        try:
            for _ in range(20):
                try:
                    await asyncio.wait_for(event.wait(), 15)
                    event.clear()
                    yield "data: refresh\n\n"
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            db.subscribers[c].discard(event)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@router.get("/raid")
async def raid_status(c: int, user: User = Depends(member)):
    return await db.one("raid_state", chat_id=c) or {}


@router.post("/raid")
async def raid_mode(c: int, enable: bool, user: User = Depends(admin)):
    from bot.handlers.community import raid

    await premium.require(user.id, "raid")
    seconds = (await db.group(c))["s"].raid_duration if enable else 0
    await raid(c, seconds)
    await db.log(c, user.actor, "raid", reason=f"{seconds} seconds", source="web")
