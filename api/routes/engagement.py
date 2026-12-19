from bot import premium
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, AwareDatetime
from bot import db
from bot.handlers import federations, community, content
from api.auth import User, member, admin

router = APIRouter(prefix="/groups/{c}")


class Post(BaseModel):
    body: str = Field(max_length=3900)
    media: content.Media | None = None
    due: AwareDatetime
    interval_seconds: int = Field(0, ge=0, le=31536000)
    min_xp: int = Field(0, ge=0, le=100000000)


@router.get("/engagement")
async def data(c: int, user: User = Depends(member)):
    denied = await premium.restricted(user.id, {"invite", "leaderboard"})
    return dict(
        giveaways=await db.get("giveaways", chat_id=f"eq.{c}", order="due.desc"),
        posts=await db.get(
            "scheduled_messages", chat_id=f"eq.{c}", kind="eq.post", order="due"
        ),
        links=[] if "invite" in denied else await db.rpc("campaigns", c=c),
        leaders=[] if "leaderboard" in denied else await db.rpc("leaders", c=c, days=0),
    )


@router.post("/engagement/{kind}")
async def create(c: int, kind: str, data: Post, user: User = Depends(admin)):
    await premium.require(
        user.id,
        {
            "post": "schedule",
            "reroll": "giveaway",
            "giveaway": "giveaway",
            "invite": "invite",
        }.get(kind),
    )
    if not data.body.strip() and not (kind == "post" and data.media):
        raise ValueError("Content is required.")
    if kind == "invite":
        result = await community.invite(c, data.body)
    elif kind == "reroll":
        result = await community.draw(c, data.body, True)
    elif kind == "giveaway":
        result = await community.giveaway(
            c, data.body, data.due.isoformat(), data.min_xp
        )
    elif kind == "cancel":
        result = await db.remove(
            "scheduled_messages", chat_id=c, id=data.body, kind="post"
        )
    elif kind == "post":
        if 0 < data.interval_seconds < 60:
            raise ValueError("Minimum recurrence is one minute.")
        result = await db.put(
            "scheduled_messages",
            chat_id=c,
            due=data.due.isoformat(),
            interval_seconds=data.interval_seconds,
            payload=data.model_dump(include={"body", "media"}),
        )
    else:
        raise ValueError("Invalid action.")
    await db.log(c, user.actor, kind, reason=data.body[:150], source="web")
    return result


@router.get("/federation")
async def state(c: int, user: User = Depends(member)):
    return await federations.state(c)


class Federation(BaseModel):
    action: str
    arg: str = Field("", max_length=1500)
    items: list[dict] | None = None


@router.post("/federation")
async def manage(c: int, data: Federation, user: User = Depends(admin)):
    await premium.require(user.id, "federation")
    return await federations.manage(
        c, user.actor, data.action, data.arg, user.role, "web", data.items
    )
