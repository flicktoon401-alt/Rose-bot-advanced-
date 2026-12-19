import time
from fastapi import APIRouter, Depends
from api.auth import owner
from bot import db

start = time.monotonic()
router = APIRouter()


@router.get("/global", dependencies=[Depends(owner)])
async def global_data():
    return {
        **await db.rpc("global_stats"),
        "uptime": int(time.monotonic() - start),
        "errors": await db.get("errors", order="created_at.desc", limit=100),
    }
