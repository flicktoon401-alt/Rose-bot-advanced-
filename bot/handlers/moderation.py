from ..locales import locale
from aiogram.types import ChatPermissions

from .. import db
from .. import utils as t

ACTIONS = [
    "ban",
    "tban",
    "unban",
    "kick",
    "mute",
    "tmute",
    "unmute",
    "warn",
    "warns",
    "rmwarn",
    "resetwarns",
    "approve",
    "unapprove",
    "promote",
    "demote",
    "resetxp",
    "usernote",
]


def threshold(n, s):
    return s.warn_mode if n >= s.warn_limit else None


async def restrict(c, u, muted, until=None):
    permissions = (
        ChatPermissions(can_send_messages=False)
        if muted
        else (await t.bot.get_chat(c)).permissions
    )
    await t.bot.restrict_chat_member(
        c, u, permissions, until_date=until, use_independent_chat_permissions=True
    )


async def act(c, u, cmd, actor, reason="", seconds=None, source="bot"):
    if not u or u <= 0 or cmd not in ACTIONS:
        raise ValueError("Provide a valid user ID and action.")
    async with db.locks["act", c, u]:
        return await execute(c, u, cmd, actor, reason, seconds, source)


async def execute(c, u, cmd, actor, reason, seconds, source):
    g = await db.group(c)
    s = g["s"]
    bot = t.bot
    k = dict(chat_id=c, user_id=u)
    if cmd == "warns":
        items = await db.get(
            "warns", **db.eq(**k), active="eq.true", order="created_at.desc"
        )
        return (
            f"{len(items)}/{s.warn_limit} warnings\n"
            + "\n".join(r["reason"] or "No reason" for r in items)[:3500]
        )
    if cmd not in (
        "demote",
        "promote",
        "usernote",
        "resetwarns",
        "rmwarn",
        "unapprove",
        "unmute",
        "unban",
    ) and (u == bot.id or await t.role(c, u, fresh=source == "web")):
        raise PermissionError("Administrators are protected.")
    if cmd in ("promote", "demote"):
        if actor[0] == u or await t.role(c, actor[0], fresh=True) != "owner":
            raise PermissionError("Only the owner may change administrators.")
        await t.require(c, "promote_members")
        yes = cmd == "promote"
        await bot.promote_chat_member(
            c,
            u,
            **{
                "can_" + p: yes
                for p in [
                    "manage_chat",
                    "delete_messages",
                    "restrict_members",
                    "invite_users",
                    "pin_messages",
                    "change_info",
                    "manage_video_chats",
                    "manage_topics",
                ]
            },
            can_promote_members=False,
            is_anonymous=False,
        )
        t.admins.pop(c, None)
        if yes and reason:
            await bot.set_chat_administrator_custom_title(c, u, reason[:16])
    elif cmd == "warn":
        if not await db.one("members", **k):
            await db.put("members", **k, name=str(u))
        n = await db.rpc(
            "issue_warning",
            c=c,
            u=u,
            a=actor[0],
            r=reason,
            lim=s.warn_limit,
            w=db.uid(),
        )
        await db.log(c, actor, cmd, u, reason, source)
        if mode := threshold(n, s):
            result = await execute(
                c,
                u,
                mode,
                actor,
                "Warning limit · " + reason,
                s.penalty_seconds,
                source,
            )
            await db.patch("warns", {"active": False}, **k, active=True)
            return f"{n} warnings · {result}"
        return locale(s).warn.format(n=n, limit=s.warn_limit, user=u)
    elif cmd in ("resetwarns", "rmwarn"):
        if cmd == "rmwarn":
            rows = await db.get(
                "warns",
                **db.eq(**k),
                active="eq.true",
                order="created_at.desc",
                limit=1,
            )
            if rows:
                await db.patch("warns", {"active": False}, id=rows[0]["id"])
        else:
            await db.patch("warns", {"active": False}, **k)
    elif cmd == "approve":
        await db.put("approvals", **k)
    elif cmd == "unapprove":
        await db.remove("approvals", **k)
    elif cmd == "resetxp":
        await db.patch("members", {"xp": 0, "level": 0}, **k)
    elif cmd != "usernote":
        await t.require(c, "restrict_members")
        if cmd.startswith("t"):
            if not seconds or not 31 <= seconds <= 31536000:
                raise ValueError(
                    "Temporary restrictions require 31 seconds to 365 days."
                )
            cmd = cmd[1:]
        else:
            seconds = None
        until = t.after(seconds) if seconds else None
        if cmd == "ban":
            await bot.ban_chat_member(c, u, until_date=until)
        if cmd == "kick":
            await bot.ban_chat_member(c, u, until_date=t.after(60))
        if cmd in ("unban", "kick"):
            await bot.unban_chat_member(c, u, only_if_banned=True)
        if cmd in ("mute", "unmute"):
            await restrict(c, u, cmd == "mute", until)
        if cmd in ("mute", "ban"):
            await db.put(
                cmd + "s",
                **k,
                reason=reason,
                expires_at=until.isoformat() if until else None,
                created_at=db.now().isoformat(),
            )
        else:
            await db.remove("mutes" if cmd == "unmute" else "bans", **k)
        if not await db.one("members", **k):
            await db.put("members", **k, name=str(u))
        await db.patch(
            "members",
            {
                "status": dict(
                    ban="banned",
                    kick="left",
                    mute="muted",
                    unban="left",
                    unmute="member",
                )[cmd]
            },
            **k,
        )
    await db.log(c, actor, cmd, u, reason, source)
    return f"{cmd.capitalize()} · {u}"
