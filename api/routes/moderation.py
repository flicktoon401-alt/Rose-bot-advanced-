from bot import premium
import csv
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from bot import db
from api.auth import member, User

router = APIRouter(prefix="/groups/{c}")


@router.get("/log")
async def logs(
    c: int,
    action: str = "",
    admin_id: int | None = None,
    user_id: int | None = None,
    start: date | None = None,
    end: date | None = None,
    q: str = Query("", max_length=120),
    page: int = Query(0, ge=0),
    download: bool = False,
    user: User = Depends(member),
):
    params = db.eq(
        chat_id=c,
        **{
            k: v
            for k, v in dict(action=action, admin_id=admin_id, user_id=user_id).items()
            if v
        },
    )
    if q:
        params["reason"] = "ilike.*" + q + "*"
    if start or end:
        params["and"] = (
            "("
            + ",".join(
                ([f"created_at.gte.{start}"] if start else [])
                + ([f"created_at.lt.{end + timedelta(days=1)}"] if end else [])
            )
            + ")"
        )
    params["order"] = "created_at.desc,id"
    if not download:
        return await db.get("mod_log", **params, offset=page * 50, limit=50)

    async def generate():
        offset = 0
        cols = "created_at action admin_id admin_name user_id reason source".split()
        while True:
            rows = await db.get("mod_log", **params, offset=offset, limit=500)
            out = io.StringIO()
            writer = csv.writer(out)
            if not offset:
                writer.writerow(cols)
            for row in rows:
                writer.writerow(
                    [
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "-", "@"))
                        else v
                        for v in [row[k] for k in cols]
                    ]
                )
            yield out.getvalue()
            if len(rows) < 500:
                break
            offset += 500

    await premium.require(user.id, "export_log")
    await db.log(c, user.actor, "export_log", source="web")
    return StreamingResponse(
        generate(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="moderation.csv"'},
    )
