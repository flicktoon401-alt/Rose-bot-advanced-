import json

from aiogram.types import BufferedInputFile

from .. import config, db
from .. import utils as t
from ..keyboards import keys
from ..locales import locale
from . import content, moderation

MODULES = {
    "Moderation": "ban tban unban kick mute tmute unmute dban dmute sban stban skick smute stmute sunban sunmute swarn kickme warn warns rmwarn resetwarns warnlimit warnmode promote demote adminlist admincache approve unapprove approved purge del pin unpin unpinall pinned report",
    "Protection": "lock unlock locks block unblock blocklist allow disallow allowlist flood captcha raid",
    "Content": "setwelcome setgoodbye setrules rules save get notes clear filter stop filters",
    "Community": "rank leaderboard rep giveaway reroll invite schedule remind",
    "Federation": "newfed joinfed leavefed fedadmin unfedadmin fban unfban fedexport fedimport",
    "Management": "panel connect disable enable set export import id info help start role faq usernote resetxp",
}
COMMANDS = " ".join(MODULES.values()).split()
PUBLIC = [
    "start",
    "help",
    "rules",
    "report",
    "get",
    "notes",
    "rank",
    "leaderboard",
    "rep",
    "id",
    "info",
    "kickme",
    "pinned",
    "adminlist",
]


def help_keys():
    return keys(*[[(name, "help:" + name)] for name in MODULES])


def token(arg):
    args = arg.split(maxsplit=1)
    return (args + ["", ""])[:2]


async def target(m, c, arg):
    if m.chat.id == c and m.reply_to_message and m.reply_to_message.from_user:
        return m.reply_to_message.from_user.id, arg
    raw, reason = token(arg)
    if raw.startswith("@"):
        rows = await db.get(
            "members", chat_id=f"eq.{c}", username="ilike." + raw[1:], limit=2
        )
        if len(rows) == 1 and rows[0]["username"].lower() == raw[1:].lower():
            return rows[0]["user_id"], reason
    if not raw.isdigit():
        raise ValueError("Reply to a member or provide their numeric ID.")
    return int(raw), reason


async def command(m, g, cmd, arg, role):
    c = g["chat_id"]
    s = g["s"]
    u = m.from_user.id
    actor = (u, m.from_user.full_name)
    if any(r["name"] == cmd for r in g["disabled_commands"]) and cmd != "enable":
        return
    if cmd not in PUBLIC:
        if not role:
            raise PermissionError(locale(s).denied)
        t.authorize(role, cmd)
    a, b = token(arg)
    raw = cmd
    silent = cmd.startswith("s") and cmd[1:] in moderation.ACTIONS
    if silent or cmd in ("dban", "dmute"):
        cmd = cmd[1:]
    reply = m.reply_to_message if m.chat.id == c else None
    if cmd != raw and any(r["name"] == cmd for r in g["disabled_commands"]):
        return
    if cmd in moderation.ACTIONS or cmd == "kickme":
        who, reason = (
            await target(m, c, arg) if cmd != "kickme" else (u, "Self removal")
        )
        if raw in ("dban", "dmute"):
            if not reply:
                raise ValueError("Reply to the message to delete.")
            await t.require(c, "delete_messages")
            await reply.delete()
        sec = None
        if cmd in ("tban", "tmute"):
            period, reason = token(reason)
            sec = t.duration(period)
        result = await moderation.act(
            c, who, "kick" if cmd == "kickme" else cmd, actor, reason, sec
        )
        if silent:
            if c == m.chat.id:
                await m.delete()
            return
        return await m.answer(result)
    if cmd in ("adminlist", "admincache"):
        return await m.answer(
            "\n".join(
                v.user.full_name
                for v in (await t.adminlist(c, cmd == "admincache")).values()
            )
        )
    if cmd in ("pin", "unpin", "unpinall", "purge", "del", "pinned"):
        if cmd == "pinned":
            msg = (await t.bot.get_chat(c)).pinned_message
            return await m.answer(
                t.jump(c, msg.message_id) if msg else "No pinned message."
            )
        await t.require(c, "pin_messages" if "pin" in cmd else "delete_messages")
        mid = reply.message_id if reply else int(a) if a.isdigit() else None
        if not mid and cmd not in ("unpin", "unpinall"):
            raise ValueError("Reply or give a message ID.")
        if cmd == "pin":
            await t.bot.pin_chat_message(c, mid)
        if cmd == "unpin":
            await t.bot.unpin_chat_message(c, mid)
        if cmd == "unpinall":
            await t.bot.unpin_all_chat_messages(c)
        if cmd in ("purge", "del"):
            end = (
                m.message_id
                if cmd == "purge" and m.chat.id == c
                else int(b)
                if cmd == "purge" and b
                else mid
            )
            if not 0 <= end - mid < 1000:
                raise ValueError("Select 1–1000 messages.")
            for start in range(mid, end + 1, 100):
                await t.bot.delete_messages(
                    c, list(range(start, min(start + 100, end + 1)))
                )
    elif cmd in ("rules", "get", "id", "info", "report"):
        if cmd == "rules":
            return await t.send(
                u if s.private_rules else m.chat.id,
                s.rules or locale(s).rules,
                user=m.from_user,
                g=g,
            )
        if cmd == "get":
            if not a or not await content.respond(m, g, "", a):
                await m.answer(locale(s).missing)
            return
        if cmd == "report":
            if c != m.chat.id:
                raise ValueError("Report in the group.")
            await t.notify(
                c,
                f"Report in {g['title']} by {actor[1]}\n{arg}",
                keys([("View message", t.jump(c, (reply or m).message_id))]),
            )
        else:
            who = (await target(m, c, arg))[0] if a or reply else u
            member = await db.one("members", chat_id=c, user_id=who) or {}
            return await m.answer(
                f"Group {c} · User {who}\n{member.get('name', '')} · {member.get('status', '')} · {member.get('xp', 0)} XP"
            )
    elif cmd in ("approved", "locks", "allowlist", "blocklist", "filters", "notes"):
        rows = g["approvals" if cmd == "approved" else cmd]
        return await m.answer(
            (
                "\n".join(str(r.get("name", r.get("user_id"))) for r in rows)
                or locale(s).empty
            )[:4000]
        )
    elif cmd in (
        "lock",
        "unlock",
        "disable",
        "enable",
        "allow",
        "disallow",
        "block",
        "unblock",
        "save",
        "clear",
        "filter",
        "stop",
    ):
        table = next(
            table
            for table, pair in zip(
                config.TABLES,
                (
                    "lock unlock",
                    "disable enable",
                    "block unblock",
                    "allow disallow",
                    "save clear",
                    "filter stop",
                ),
            )
            if cmd in pair.split()
        )
        attach = t.media(m) or t.media(m.reply_to_message)
        body = b or (
            m.reply_to_message.text or m.reply_to_message.caption or ""
            if m.reply_to_message
            else ""
        )
        await content.save(
            c,
            table,
            content.Item(
                name=a,
                body=body,
                action=b or "delete" if cmd == "block" else "delete",
                media=attach,
            ),
            cmd in ("unlock", "enable", "disallow", "unblock", "clear", "stop"),
        )
    elif cmd in (
        "set",
        "setrules",
        "setwelcome",
        "setgoodbye",
        "warnlimit",
        "warnmode",
        "captcha",
        "flood",
    ):
        if cmd == "set":
            changes = {a: b}
        elif cmd == "flood":
            changes = {"flood_count": a, "flood_window": b or "0"}
        else:
            changes = {
                dict(warnlimit="warn_limit", warnmode="warn_mode").get(
                    cmd, cmd.removeprefix("set")
                ): arg
            }
        await t.check_channel(changes.get("log_channel"), u)
        await db.settings(c, changes)
    elif cmd == "faq":
        await db.put("ai_knowledge", chat_id=c, body=arg)
    elif cmd == "export":
        return await m.answer_document(
            BufferedInputFile(
                json.dumps(backup(g), ensure_ascii=False).encode(),
                filename="settings.json",
            )
        )
    elif cmd == "import":
        await restore(c, await document(m), u)
    else:
        from .community import run

        return await run(m, g, cmd, arg, actor, role)
    await db.log(
        c, actor, cmd, reason=arg[:200] if cmd not in ("faq", "set") else a[:30]
    )
    await m.answer(locale(s).done)


async def document(m):
    doc = m.document or (m.reply_to_message and m.reply_to_message.document)
    if not doc or (doc.file_size or 0) > 1000000:
        raise ValueError("Attach a JSON document up to 1 MB.")
    return json.loads((await t.bot.download(doc)).read())


def backup(g):
    return {
        "settings": g["s"].model_dump(),
        **{
            k: [{a: b for a, b in row.items() if a != "chat_id"} for row in g[k]]
            for k in config.TABLES[:6]
        },
    }


async def restore(c, data, actor_id):
    if not isinstance(data, dict) or not isinstance(data.get("settings"), dict):
        raise ValueError("Invalid backup.")
    s = config.Settings(**data["settings"])
    await t.check_channel(s.log_channel, actor_id)
    if any(
        not isinstance(data.get(k, []), list)
        or any(not isinstance(r, dict) for r in data[k])
        for k in config.TABLES[:6]
        if k in data
    ):
        raise ValueError("Invalid collection in backup.")
    rows = {
        k: [content.validate(k, content.Item(**r)) for r in data.get(k, [])]
        for k in config.TABLES[:6]
    }
    await db.rpc("restore_group", c=c, cfg=s.model_dump(), items=rows)
    db.invalidate(c)
