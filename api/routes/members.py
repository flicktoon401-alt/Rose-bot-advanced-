from bot import premium
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from bot import db, utils as t
from bot.handlers.moderation import act
from api.auth import member, User

router = APIRouter(prefix="/groups/{c}")


@router.get("/members")
async def members(
    c: int,
    q: str = Query("", max_length=100),
    page: int = Query(0, ge=0),
    user: User = Depends(member),
):
    return await db.rpc("search_members", c=c, term=q, skip=page * 50)


@router.get("/members/{u}")
async def history(
    c: int, u: int, page: int = Query(0, ge=0), user: User = Depends(member)
):
    return await db.get(
        "mod_log",
        **db.eq(chat_id=c, user_id=u),
        order="created_at.desc",
        offset=page * 100,
        limit=100,
    )


class Action(BaseModel):
    action: str
    reason: str = Field("", max_length=1000)
    seconds: int | None = None


@router.post("/members/{u}")
async def moderate(c: int, u: int, data: Action, user: User = Depends(member)):
    t.authorize(user.role, data.action)
    await premium.require(user.id, premium.COMMANDS.get(data.action))
    result = await act(c, u, data.action, user.actor, data.reason, data.seconds, "web")
    return {"message": result}


@router.get("/restrictions")
async def restrictions(c: int, user: User = Depends(member)):
    return {
        k: await db.all_rows(k, chat_id=f"eq.{c}", order="created_at.desc")
        for k in ("bans", "mutes")
    }
