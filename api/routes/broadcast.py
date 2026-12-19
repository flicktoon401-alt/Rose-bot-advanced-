from bot import premium
import asyncio
from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, AwareDatetime
from bot import config, db, utils as t
from bot.handlers.content import Media
from api.auth import admin, User

router = APIRouter(prefix="/groups/{c}")


class Broadcast(BaseModel):
    target: Literal["group", "admins", "users"]
    body: str = Field(max_length=3900)
    media: Media | None = None
    due: AwareDatetime


@router.get("/broadcast")
async def report(c: int, user: User = Depends(admin)):
    return await db.get("broadcasts", chat_id=f"eq.{c}", order="due.desc", limit=100)


@router.post("/broadcast")
async def create(c: int, data: Broadcast, user: User = Depends(admin)):
    await premium.require(user.id, "broadcast")
    if data.target == "users" and user.id != config.OWNER:
        raise PermissionError("Only the bot owner can contact all users.")
    if not data.body and not data.media:
        raise ValueError("Add content to send.")
    row = await db.put(
        "broadcasts", chat_id=c, admin_id=user.id, **data.model_dump(mode="json")
    )
    await db.log(c, user.actor, "broadcast", reason=data.target, source="web")
    return row


async def deliver():
    rows = await db.get(
        "broadcasts",
        complete="eq.false",
        due="lte." + db.now().isoformat(),
        order="due",
        limit=5,
    )
    for row in rows:
        c = row["chat_id"]
        target = row["target"]
        cursor = row["cursor_id"]
        try:
            if c is None:
                allowed = row["admin_id"] == config.OWNER and target in (
                    "groups",
                    "users",
                )
            else:
                allowed = target in ("users", "admins", "group") and (
                    row["admin_id"] == config.OWNER
                    if target == "users"
                    else await t.role(c, row["admin_id"], web=True, fresh=True)
                    in ("owner", "admin")
                )
            if not allowed:
                await db.patch(
                    "broadcasts",
                    {"complete": True, "failed": row["failed"] + 1},
                    id=row["id"],
                )
                continue
            if target == "users":
                ids = [
                    a["user_id"]
                    for a in await db.get(
                        "bot_users", user_id=f"gt.{cursor}", order="user_id", limit=50
                    )
                ]
            elif target == "groups":
                # Telegram group IDs are negative. Page from zero towards smaller IDs.
                ids = [
                    a["chat_id"]
                    for a in await db.get(
                        "groups",
                        active="eq.true",
                        chat_id=f"lt.{cursor}",
                        order="chat_id.desc",
                        select="chat_id",
                        limit=50,
                    )
                ]
            elif target == "admins":
                ids = sorted(
                    u
                    for u, a in (await t.adminlist(c)).items()
                    if not a.user.is_bot and u > cursor
                )
            else:
                ids = [c]
            g = await db.group(c) if c else None
            for dest in ids:
                try:
                    await t.send(dest, row["body"], row["media"], g=g)
                    row["sent"] += 1
                except (t.TelegramBadRequest, t.TelegramForbiddenError):
                    row["failed"] += 1
                except Exception:
                    # Preserve delivered recipients before retrying a transient failure.
                    if cursor != row["cursor_id"]:
                        await db.patch(
                            "broadcasts",
                            dict(
                                sent=row["sent"], failed=row["failed"], cursor_id=cursor
                            ),
                            id=row["id"],
                        )
                    raise
                cursor = dest
                await asyncio.sleep(0.065)
            await db.patch(
                "broadcasts",
                dict(
                    sent=row["sent"],
                    failed=row["failed"],
                    cursor_id=cursor,
                    complete=target not in ("users", "groups") or len(ids) < 50,
                ),
                id=row["id"],
            )
        except Exception as e:
            await db.error(e)
