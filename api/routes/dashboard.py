from fastapi import APIRouter, Depends
from bot import db
from bot.handlers.pm_panel import groups
from api.auth import User, session, member

router = APIRouter()


@router.get("/overview")
async def overview(user: User = Depends(session)):
    return await db.rpc("dashboard", ids=[g["chat_id"] for g in await groups(user.id)])


@router.get("/groups/{c}/dashboard")
async def dashboard(c: int, user: User = Depends(member)):
    return await db.rpc("dashboard", ids=[c])
