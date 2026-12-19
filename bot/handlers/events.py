import time
from collections import defaultdict, deque

from .. import db
from .. import utils as t
from . import captcha, community, content
from .moderation import act

joins = defaultdict(deque)


async def membership(event):
    c = event.chat.id
    user = event.new_chat_member.user
    u = user.id
    if event.chat.type not in ("group", "supergroup"):
        return
    if (
        any(
            x.status in ("creator", "administrator")
            for x in (event.new_chat_member, event.old_chat_member)
        )
        or u == t.bot.id
    ):
        t.admins.pop(c, None)
    g = await db.group(c, event.chat.title)
    s = g["s"]

    def present(member):
        return member.status not in ("left", "kicked") and getattr(
            member, "is_member", True
        )

    joining = present(event.new_chat_member)
    if u == t.bot.id:
        await db.patch(
            "groups", {"active": joining, "title": event.chat.title}, chat_id=c
        )
        if joining:
            await db.patch(
                "groups",
                {"member_count": await t.bot.get_chat_member_count(c)},
                chat_id=c,
            )
        return
    if joining == present(event.old_chat_member):
        return
    g["member_count"] = await t.bot.get_chat_member_count(c)
    await db.patch("groups", {"member_count": g["member_count"]}, chat_id=c)
    db.stats.count(c, "joins" if joining else "leaves")
    await db.put(
        "members",
        chat_id=c,
        user_id=u,
        name=user.full_name,
        username=user.username,
        status="member"
        if joining
        else "left"
        if event.new_chat_member.status != "kicked"
        else "banned",
        **({"joined_at": db.now().isoformat()} if joining else {}),
    )
    await db.log(c, t.SYSTEM, "join" if joining else "leave", u, user.full_name)
    if not joining:
        await db.remove("captcha_pending", chat_id=c, user_id=u)
        return await content.greet(g, user, False)
    if event.invite_link and await db.one(
        "invite_links", link=event.invite_link.invite_link, chat_id=c
    ):
        await db.put("invite_joins", link=event.invite_link.invite_link, user_id=u)
    if await t.role(c, u):
        return
    if user.is_bot:
        if any(r["name"] == "bot" for r in g["locks"]) and not any(
            r["name"] in (str(u), "@" + (user.username or "").lower())
            for r in g["allowlist"]
        ):
            await act(c, u, "kick", t.SYSTEM, "Bot lock")
        return
    fed = await db.one("fed_members", chat_id=c)
    if fed and await db.one("fed_bans", fed_id=fed["fed_id"], user_id=u):
        return await act(c, u, "ban", t.SYSTEM, "Federation · listed")
    q = joins[c]
    at = time.monotonic()
    q.append(at)
    while q and q[0] < at - s.raid_window:
        q.popleft()
    raid = await db.one("raid_state", chat_id=c)
    if (
        raid
        and raid["expires_at"] > db.now().isoformat()
        or s.raid_threshold
        and len(q) > s.raid_threshold
    ):
        if not raid or raid["expires_at"] <= db.now().isoformat():
            await community.raid(c, s.raid_duration)
            q.clear()
        return await act(
            c, u, s.raid_mode, t.SYSTEM, "Raid protection", s.raid_duration
        )
    async with db.locks["verify", c, u]:
        try:
            await captcha.advance(c, u, s)
        except Exception:
            if captcha.stages(s) and not await db.one("mutes", chat_id=c, user_id=u):
                await captcha.restrict(c, u, False)
            raise
    await content.greet(g, user, True)
