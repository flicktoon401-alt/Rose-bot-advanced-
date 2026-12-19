from bot import premium
from fastapi import APIRouter, Depends
from bot import db
from bot.handlers.pm_panel import groups
from api.auth import User, session, member

router = APIRouter()


@router.get("/overview")
async def overview(user: User = Depends(session)):
    await premium.require(user.id, "dashboard")
    return await db.rpc("dashboard", ids=[g["chat_id"] for g in await groups(user.id)])


@router.get("/groups/{c}/dashboard")
async def dashboard(c: int, user: User = Depends(member)):
    await premium.require(user.id, "dashboard")
    return await db.rpc("dashboard", ids=[c])


@router.get("/personal")
async def personal(user: User = Depends(session)):
    """Only show the signed-in member's own recorded activity."""
    await premium.require(user.id, "personal")
    return await db.all_rows(
        "members",
        select="messages_count,xp,level,reputation,last_active,groups!inner(title)",
        user_id=f"eq.{user.id}",
        status="in.(member,muted)",
        order="last_active.desc.nullslast,chat_id",
        **{"groups.active": "eq.true"},
    )
