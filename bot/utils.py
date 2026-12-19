import fnmatch
import html
import random
import re
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from . import config, db
from .keyboards import keys

bot: Bot | None = None
admins = {}
SYSTEM = (0, "Aegis")


def duration(v):
    m = re.fullmatch(r"([1-9]\d{0,7})([smhdw])", v.lower())
    if not m:
        raise ValueError("Use a duration such as 15m, 4h or 3d.")
    n = int(m[1]) * dict(s=1, m=60, h=3600, d=86400, w=604800)[m[2]]
    if n > 31536000:
        raise ValueError("Maximum duration is 365 days.")
    return n


def after(seconds):
    return db.now() + timedelta(seconds=seconds)


def local(s):
    return db.now().astimezone(ZoneInfo(s.timezone))


def hours(h, start, end):
    return start <= h < end if start < end else h >= start or h < end


def match(text, pattern):
    return fnmatch.fnmatchcase(text.casefold(), "*" + pattern.casefold() + "*")


def trigger(text, name):
    return any(
        re.search(r"(?<!\w)" + re.escape(t.strip()) + r"(?!\w)", text, re.IGNORECASE)
        for t in name.split("|")
        if t.strip()
    )


async def adminlist(c, fresh=False):
    if not fresh and c in admins and admins[c][0] > time.monotonic():
        return admins[c][1]
    entries = await bot.get_chat_administrators(c)
    users = {a.user.id: a for a in entries}
    prior = admins.get(c)
    if c in db.cache and (not prior or set(prior[1]) != set(users)):
        await db.rpc(
            "sync_admins",
            c=c,
            entries=[{"id": u, "name": a.user.full_name} for u, a in users.items()],
        )
    admins[c] = (time.monotonic() + 60, users)
    return users


async def check_channel(channel, u):
    if channel and int(channel) != 0:
        if int(channel) >= 0 or (
            await bot.get_chat_member(int(channel), u)
        ).status not in ("creator", "administrator"):
            raise PermissionError("You must administer the destination log channel.")


async def role(c, u, web=False, fresh=False):
    if u == config.OWNER and u:
        return "owner"
    a = (await adminlist(c, fresh)).get(u)
    if web and not a:
        return None
    if a and a.status == "creator":
        return "owner"
    g = await db.group(c)
    return next(
        (r["role"] for r in g["group_roles"] if r["user_id"] == u),
        "admin" if a else None,
    )


def authorize(r, cmd):
    if not r or (
        r == "moderator"
        and cmd not in ("warn", "mute", "tmute", "warns", "adminlist", "rank")
    ):
        raise PermissionError("This requires a full administrator.")


async def require(c, permission):
    me = await bot.get_chat_member(c, bot.id)
    if me.status != "creator" and not getattr(me, "can_" + permission, False):
        raise PermissionError(
            "Give the bot the “" + permission.replace("_", " ") + "” permission."
        )


def media(m):
    if not m:
        return None
    if m.photo:
        return {"kind": "photo", "id": m.photo[-1].file_id}
    for k in ("video", "animation", "document", "sticker", "voice", "audio"):
        if f := getattr(m, k, None):
            return {"kind": k, "id": f.file_id}
    return None


def render(template, user=None, g=None):
    g = g or {}
    s = g.get("s", config.Settings())
    esc = html.escape
    text = esc(random.choice(template.split("%%%")).strip(), quote=False)
    buttons = []

    def link(m):
        url = html.unescape(m[2])
        if "://" not in url:
            url = "https://" + url
        buttons.append([(html.unescape(m[1]), url)])
        return ""

    text = re.sub(
        r"\[([^\]]+)\]\(buttonurl://((?:https?://|tg://)?[a-zA-Z0-9][^\s):]*(?::[0-9]+[^\s)]*)?)\)",
        link,
        text,
    )
    text = re.sub(
        r'\[([^\]]+)\]\((https?://[^\s)"<>]+)\)', r'<a href="\2">\1</a>', text
    )
    for pat, tag in [
        (r"\*\*(.+?)\*\*", "b"),
        (r"\*(.+?)\*", "b"),
        (r"_(.+?)_", "i"),
        (r"`(.+?)`", "code"),
        (r"~(.+?)~", "s"),
    ]:
        text = re.sub(pat, lambda m: f"<{tag}>{m[1]}</{tag}>", text)
    vals = {
        "chatname": esc(g.get("title", "")),
        "count": str(g.get("member_count", 0)),
        "rules": esc(s.rules),
    }
    if user:
        vals.update(
            first=esc(user.first_name),
            last=esc(user.last_name or ""),
            username=esc("@" + user.username if user.username else user.first_name),
            mention=f'<a href="tg://user?id={user.id}">{esc(user.first_name)}</a>',
            id=str(user.id),
        )
    text = re.sub(r"\{(\w+)\}", lambda m: vals.get(m[1], m[0]), text)
    for emoji, eid in config.CUSTOM_EMOJI.items():
        if eid:
            text = text.replace(emoji, f'<tg-emoji emoji-id="{eid}">{emoji}</tg-emoji>')
    return text.strip(), keys(*buttons) if buttons else None


async def send(c, body, attachment=None, user=None, g=None, keyboard=None):
    txt, kb = render(body or "", user, g)
    opts = dict(parse_mode="HTML", reply_markup=keyboard or kb)
    if attachment:
        kind = attachment["kind"]
        if kind == "sticker":
            sent = await bot.send_sticker(
                c,
                attachment["id"],
                reply_markup=opts["reply_markup"] if not txt else None,
            )
            if not txt:
                return sent
        else:
            return await getattr(bot, "send_" + kind)(
                c, attachment["id"], caption=txt or None, **opts
            )
    return await bot.send_message(c, txt or "Open below", **opts)


async def notify(c, text, kb=None):
    for a in (await adminlist(c)).values():
        if a.user.is_bot:
            continue
        try:
            await bot.send_message(a.user.id, text[:4000], reply_markup=kb)
        except (TelegramForbiddenError, TelegramBadRequest):
            continue


def jump(c, m):
    return f"https://t.me/c/{str(c).removeprefix('-100')}/{m}"
