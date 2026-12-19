import uuid

from .. import db
from .. import utils as t
from .commands import token
from .moderation import act


async def state(c):
    link = await db.one("fed_members", chat_id=c)
    if not link:
        return {}
    f = await db.one("federations", id=link["fed_id"])
    return {
        **f,
        "admins": await db.get("fed_admins", fed_id="eq." + f["id"]),
        "bans": await db.all_rows("fed_bans", fed_id="eq." + f["id"], order="user_id"),
    }


async def manage(c, actor, cmd, arg, role, source="bot", items=None):
    u = actor[0]
    f = await state(c)
    a, b = token(arg)
    if role != "owner":
        t.authorize(role, cmd)
    if cmd in ("newfed", "joinfed", "leavefed"):
        if role != "owner":
            raise PermissionError(
                "Only a group owner can change federation membership."
            )
        if cmd == "leavefed":
            await db.remove("fed_members", chat_id=c)
        else:
            if f:
                raise ValueError("Leave the current federation first.")
            if cmd == "newfed":
                f = await db.put("federations", owner_id=u, name=arg[:80])
            else:
                f = await db.one("federations", id=str(uuid.UUID(a)))
            if not f:
                raise ValueError("Federation not found.")
            await db.put("fed_members", chat_id=c, fed_id=f["id"])
            for item in await db.all_rows(
                "fed_bans", fed_id="eq." + f["id"], order="user_id"
            ):
                await enforce(c, item, True)
    elif not f:
        raise ValueError("Join a federation first.")
    elif cmd in ("fedadmin", "unfedadmin"):
        if u != f["owner_id"]:
            raise PermissionError("Federation owner required.")
        await (db.put if cmd == "fedadmin" else db.remove)(
            "fed_admins", fed_id=f["id"], user_id=int(a)
        )
    else:
        if u != f["owner_id"] and u not in [x["user_id"] for x in f["admins"]]:
            raise PermissionError("Federation administrator required.")
        if cmd == "fedexport":
            await db.log(c, actor, cmd, source=source)
            return f["bans"]
        if cmd not in ("fban", "unfban", "fedimport"):
            raise ValueError("Unknown federation action.")
        reason, _, proof = b.partition("|")
        rows = (
            items
            if cmd == "fedimport"
            else [dict(user_id=int(a), reason=reason, proof=proof)]
        )
        if not isinstance(rows, list) or len(rows) > 500:
            raise ValueError("Import up to 500 bans.")
        if not all(
            isinstance(r, dict)
            and str(r.get("user_id", "")).isdigit()
            and 0 < int(r["user_id"]) < 2**53
            for r in rows
        ):
            raise ValueError("Each ban needs a positive Telegram user ID.")
        groups = await db.all_rows(
            "fed_members", fed_id="eq." + f["id"], order="chat_id"
        )
        for r in rows:
            ban = cmd != "unfban"
            k = dict(fed_id=f["id"], user_id=int(r["user_id"]))
            if ban:
                await db.put(
                    "fed_bans",
                    **k,
                    reason=str(r.get("reason", ""))[:500],
                    proof=str(r.get("proof", ""))[:500],
                )
            elif not await db.remove("fed_bans", **k):
                continue
            for link in groups:
                await enforce(link["chat_id"], r, ban, actor, source)
    await db.log(c, actor, cmd, reason=arg[:300], source=source)
    return f.get("id", "Done")


async def enforce(c, r, ban, actor=t.SYSTEM, source="bot"):
    u = int(r["user_id"])
    reason = "Federation · " + str(r.get("reason", ""))
    try:
        if not ban:
            prior = await db.one("bans", chat_id=c, user_id=u)
            if not prior or not (prior["reason"] or "").startswith("Federation ·"):
                return
        elif await db.one("bans", chat_id=c, user_id=u):
            return
        result = await act(
            c, u, "ban" if ban else "unban", actor, reason, source=source
        )
        await t.notify(c, f"{result}\n{reason}")
    except (PermissionError, t.TelegramBadRequest, t.TelegramForbiddenError) as e:
        await db.error(e)
