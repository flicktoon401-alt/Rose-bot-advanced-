import asyncio
from datetime import datetime, timedelta

from .. import db
from .. import utils as t
from . import captcha, community


async def post(row):
    c = row["chat_id"]
    p = row["payload"]
    if row["kind"] == "delete":
        try:
            await t.bot.delete_message(c, p["id"])
        except t.TelegramBadRequest:
            pass
    else:
        await t.send(c, p["body"], p.get("media"), g=await db.group(c))
    if step := row["interval_seconds"]:
        due = datetime.fromisoformat(row["due"])
        due += timedelta(
            seconds=step * max(1, 1 + int((db.now() - due).total_seconds() // step))
        )
        await db.patch("scheduled_messages", {"due": due.isoformat()}, id=row["id"])
    else:
        await db.remove("scheduled_messages", id=row["id"])


async def jobs():
    due = "lte." + db.now().isoformat()
    for table, query, fn in [
        ("captcha_pending", dict(expires_at=due), captcha.timeout),
        ("scheduled_messages", dict(due=due), post),
        (
            "giveaways",
            dict(due=due, closed="eq.false"),
            lambda row: community.draw(row["chat_id"], row["id"]),
        ),
    ]:
        for r in await db.get(table, **query, limit=100):
            try:
                await fn(r)
            except Exception as e:
                await db.error(e)
    for table, status in [("bans", "left"), ("mutes", "member")]:
        rows = await db.request("DELETE", table, expires_at=due)
        for row in rows:
            await db.patch(
                "members",
                {"status": status},
                chat_id=row["chat_id"],
                user_id=row["user_id"],
                status="banned" if table == "bans" else "muted",
            )


async def minute():
    async with db.locks["flush"]:
        levels = await db.stats.flush()
    import time
    from . import busy, locks

    at = time.monotonic()
    for bucket in (busy, community.cooldowns):
        for key in list(bucket):
            if bucket[key] <= at:
                bucket.pop(key)
    for key, q in list(locks.flood.times.items()):
        if not q or q[-1] < at - 600:
            locks.flood.times.pop(key)
    for c, u, level in levels:
        if (await db.group(c))["s"].level_alerts:
            await t.bot.send_message(c, f"🏆 {u} reached level {level}!")
    for r in await db.all_rows(
        "groups", active="eq.true", select="chat_id,settings", order="chat_id"
    ):
        from ..config import Settings

        s = Settings(**r["settings"])
        c = r["chat_id"]
        dt = t.local(s)
        if (
            s.top_post == "off"
            or dt.hour != 9
            or (s.top_post == "weekly" and dt.weekday() != 0)
        ):
            continue
        day = str(dt.date())
        if not await db.one("mod_log", chat_id=c, action="top_post", reason=day):
            await t.bot.send_message(
                c, await community.leaderboard(c, 1 if s.top_post == "daily" else 7)
            )
            await db.log(c, t.SYSTEM, "top_post", reason=day)


async def repeat(fn, seconds):
    while True:
        try:
            await fn()
        except Exception as e:
            await db.error(e)
        await asyncio.sleep(seconds)
