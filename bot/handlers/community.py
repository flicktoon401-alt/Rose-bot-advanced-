from ..locales import locale
import json
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram.types import BufferedInputFile

from .. import db
from .. import utils as t
from ..keyboards import keys
from . import federations
from .commands import document, target, token

cooldowns = {}


def award(c, u, s, at):
    if at < cooldowns.get((c, u), 0):
        return 0
    cooldowns[c, u] = at + s.xp_cooldown
    return s.xp


async def leaderboard(c, period=0):
    rows = await db.rpc("leaders", c=c, days=period)
    return "🏆 Top members\n" + (
        "\n".join(f"{i}. {x['name']} · {x['xp']} XP" for i, x in enumerate(rows, 1))
        or "No activity yet."
    )


async def giveaway(c, body, due, xp):
    if not body.strip() or xp < 0 or datetime.fromisoformat(due) <= db.now():
        raise ValueError(
            "Enter a prize, future deadline and nonnegative XP requirement."
        )
    row = await db.put("giveaways", chat_id=c, body=body, due=due, min_xp=xp)
    await t.bot.send_message(
        c,
        f"{body}\nMinimum XP · {xp}\nCloses {due}",
        reply_markup=keys([("Enter giveaway", "enter:" + row["id"])]),
    )
    return row


async def enter(c, u, gid):
    row = await db.one("giveaways", id=gid, chat_id=c)
    if not row or row["closed"] or datetime.fromisoformat(row["due"]) <= db.now():
        return "Entries have closed."
    member = await db.one("members", chat_id=c, user_id=u)
    if (member or {}).get("xp", 0) < row["min_xp"]:
        return "Insufficient XP."
    if (await t.bot.get_chat_member(c, u)).status in ("left", "kicked"):
        return "Members only."
    await db.put("giveaway_entries", giveaway_id=gid, user_id=u)
    return "Entry recorded"


async def draw(c, gid, reroll=False):
    async with db.locks["draw", gid]:
        row = await db.one("giveaways", id=gid, chat_id=c)
        if not row or row["closed"] != reroll:
            raise ValueError("Check giveaway ID and closing time.")
        entries = await db.all_rows(
            "giveaway_entries", giveaway_id="eq." + gid, order="user_id"
        )
        secrets.SystemRandom().shuffle(entries)
        winner = None
        for e in entries:
            if e["user_id"] == row["winner"]:
                continue
            if (await t.bot.get_chat_member(c, e["user_id"])).status not in (
                "left",
                "kicked",
            ):
                winner = e["user_id"]
                break
        if not winner and reroll:
            raise ValueError("No other eligible members.")
        await db.patch("giveaways", {"closed": True, "winner": winner}, id=gid)
        await t.bot.send_message(
            c, f"{row['body']}\nWinner · {winner or 'No eligible entries'}"
        )


async def invite(c, name):
    await t.require(c, "invite_users")
    link = (await t.bot.create_chat_invite_link(c, name=name[:32])).invite_link
    await db.put("invite_links", link=link, chat_id=c, name=name)
    return link


async def raid(c, seconds):
    await db.put("raid_state", chat_id=c, expires_at=t.after(seconds).isoformat())
    await t.notify(c, f"Raid protection in {c} · {seconds} seconds")


async def run(m, g, cmd, arg, actor, role):
    c = g["chat_id"]
    u = actor[0]
    s = g["s"]
    a, b = token(arg)
    result = "Saved."
    if cmd == "rank":
        row = await db.one("members", chat_id=c, user_id=u) or {}
        return await m.answer(
            locale(s).rank.format(**{"level": 0, "xp": 0, "reputation": 0, **row})
        )
    if cmd == "leaderboard":
        return await m.answer(await leaderboard(c))
    if cmd == "rep":
        who, _ = await target(m, c, arg)
        if who == u or not await db.rpc("give_rep", c=c, giver=u, recipient=who):
            raise ValueError("Give reputation to another active member once per day.")
        result = "+1 reputation"
    elif cmd == "invite":
        result = await invite(c, arg)
    elif cmd == "raid":
        await raid(c, 0 if a == "off" else t.duration(a) if a else s.raid_duration)
    elif cmd == "role":
        if role != "owner":
            raise PermissionError("Group owner required.")
        if b == "remove":
            await db.remove("group_roles", chat_id=c, user_id=int(a))
        elif b in ("admin", "moderator"):
            await db.put("group_roles", chat_id=c, user_id=int(a), role=b)
        else:
            raise ValueError("Choose admin, moderator or remove.")
    elif cmd in ("schedule", "remind"):
        every, body = token(b) if cmd == "schedule" else ("once", b)
        due = (
            datetime.fromisoformat(a).replace(tzinfo=ZoneInfo(s.timezone))
            if "T" in a
            else t.after(t.duration(a))
        )
        interval = 0 if every == "once" else t.duration(every)
        if 0 < interval < 60:
            raise ValueError("Minimum recurrence is one minute.")
        if not body and not (t.media(m) or t.media(m.reply_to_message)):
            raise ValueError("Include text or media.")
        await db.put(
            "scheduled_messages",
            chat_id=c,
            due=due.isoformat(),
            interval_seconds=interval,
            payload=dict(body=body, media=t.media(m) or t.media(m.reply_to_message)),
        )
    elif cmd == "giveaway":
        xp, body = token(b)
        await giveaway(c, body, t.after(t.duration(a)).isoformat(), int(xp))
    elif cmd == "reroll":
        await draw(c, a, True)
    else:
        result = await federations.manage(
            c,
            actor,
            cmd,
            arg,
            role,
            items=await document(m) if cmd == "fedimport" else None,
        )
        if cmd == "fedexport":
            return await m.answer_document(
                BufferedInputFile(json.dumps(result).encode(), filename="bans.json")
            )
        return await m.answer(str(result))
    await db.log(c, actor, cmd, reason=arg[:250])
    await m.answer(result)
