from bot import premium
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from bot import db, utils as t
from bot.handlers import content
from api.auth import admin, member, User

router = APIRouter(prefix="/groups/{c}")


@router.post("/items/{table}")
async def edit(
    c: int,
    table: str,
    item: content.Item,
    delete: bool = False,
    user: User = Depends(admin),
):
    await premium.require(user.id, table)
    await content.save(c, table, item, delete)
    await db.log(
        c,
        user.actor,
        ("remove_" if delete else "save_") + table,
        reason=item.name,
        source="web",
    )


class Knowledge(BaseModel):
    body: str = Field(max_length=20000)


@router.post("/knowledge")
async def knowledge(c: int, data: Knowledge, user: User = Depends(admin)):
    await premium.require(user.id, "faq")
    await db.put("ai_knowledge", chat_id=c, body=data.body)
    await db.log(c, user.actor, "knowledge", source="web")


@router.get("/media/{table}/{name}")
async def preview(c: int, table: str, name: str, user: User = Depends(member)):
    if table not in ("notes", "filters"):
        raise ValueError("Unknown type.")
    row = await db.one(table, chat_id=c, name=name)
    if not row or not row["media"]:
        raise ValueError("No media.")
    media = row["media"]
    f = await t.bot.get_file(media["id"])
    if not f.file_size or f.file_size > 10000000:
        raise ValueError("Preview unavailable above 10 MB.")
    data = await t.bot.download_file(f.file_path)
    mime = {
        "photo": "image/jpeg",
        "video": "video/mp4",
        "sticker": "image/webp",
        "animation": "video/mp4",
        "audio": "audio/mpeg",
        "voice": "audio/ogg",
    }.get(media["kind"], "application/octet-stream")
    return Response(
        data.getvalue(),
        media_type=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )
