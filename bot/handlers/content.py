from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import config, db
from .. import utils as t


class Media(BaseModel):
    kind: Literal[
        "sticker", "photo", "animation", "video", "voice", "document", "audio"
    ]
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{3,1000}$")


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=150, pattern=r"^[^\n\r]+$")
    body: str = Field("", max_length=3900)
    action: Literal["delete", "ban", "mute", "warn"] = "delete"
    media: Media | None = None


def validate(table, item):
    data = item.model_dump()
    name = data["name"].strip().casefold()
    if not name:
        raise ValueError("A name is required.")
    if table == "locks" and name not in config.LOCKS:
        raise ValueError("Unknown lock.")
    if table == "disabled_commands" and name in (
        "enable",
        "panel",
        "start",
        "connect",
        "help",
    ):
        raise ValueError("This command is required for recovery.")
    row = {"name": name}
    if table == "blocklist":
        row.update(action=item.action)
    if table in ("notes", "filters"):
        if not data["media"] and not data["body"]:
            raise ValueError("Text or media required.")
        row.update(body=item.body, media=data["media"])
    if table not in config.TABLES[:6]:
        raise ValueError("Unknown collection")
    return row


async def save(c, table, item, delete=False):
    if delete:
        if table not in config.TABLES[:6]:
            raise ValueError("Unknown collection")
        await db.remove(table, chat_id=c, name=item.name.strip().casefold())
    else:
        await db.put(table, chat_id=c, **validate(table, item))


async def respond(m, g, text, note=None):
    s = g["s"]
    for r in g["notes" if note else "filters"]:
        if (note and note.casefold() == r["name"]) or (
            not note and t.trigger(text, r["name"])
        ):
            await t.send(
                m.from_user.id if note and s.private_notes else m.chat.id,
                r["body"],
                r["media"],
                m.from_user,
                g,
            )
            if not note and s.delete_trigger:
                await m.delete()
            return True
    return False


async def greet(g, user, joining):
    s = g["s"]
    c = g["chat_id"]
    body = s.welcome if joining else s.goodbye
    if not body:
        return
    msg = await t.send(c, body, user=user, g=g)
    if joining and s.clean_welcome:
        old = await db.get(
            "mod_log",
            chat_id=f"eq.{c}",
            action="eq.welcome",
            order="created_at.desc",
            limit=1,
        )
        await db.log(c, t.SYSTEM, "welcome", user.id, str(msg.message_id))
        if old:
            from aiogram.exceptions import TelegramBadRequest

            try:
                await t.bot.delete_message(c, int(old[0]["reason"]))
            except TelegramBadRequest:
                pass
    if s.auto_delete:
        await db.put(
            "scheduled_messages",
            chat_id=c,
            due=t.after(s.auto_delete).isoformat(),
            kind="delete",
            payload={"id": msg.message_id},
        )
