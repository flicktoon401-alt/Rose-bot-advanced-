import time

from aiogram import Router
from aiogram.types import CallbackQuery, ErrorEvent, Message

from .. import db
from .. import utils as t
from ..locales import locale
from . import ai_mod, captcha, community, content, events, locks
from . import commands as cm
from . import pm_panel as pm

router = Router()
router.my_chat_member.register(events.membership)
router.chat_member.register(events.membership)
busy = {}


@router.message()
@router.edited_message()
async def message(m: Message):
    text = m.text or m.caption or ""
    raw, arg = cm.token(text)
    name, _, address = raw.partition("@")
    cmd = name[1:].lower() if raw.startswith("/") else ""
    if cmd and address and address.lower() != (await t.bot.me()).username.lower():
        cmd = ""
    private = m.chat.type == "private"
    if not private and m.chat.type not in ("group", "supergroup"):
        return
    u = m.from_user.id if m.from_user else 0
    c = m.chat.id
    if private:
        await db.put("bot_users", user_id=u, name=m.from_user.full_name)
        if cmd == "cancel":
            pm.pending.pop(u, None)
            return await m.answer("Cancelled.")
        if cmd == "start" and arg.startswith("intro_"):
            c = -int(arg[6:])
            if await db.one("captcha_pending", chat_id=c, user_id=u, stage="intro"):
                pm.pending[u] = (c, "intro")
                return await m.answer((await db.group(c))["s"].intro_question)
            return
        if cmd == "id" and not arg:
            return await m.answer(f"Your ID · {u}")
        if cmd in ("start", "panel") or cmd == "connect" and not arg:
            pm.pending.pop(u, None)
            return await m.answer("Manage your groups", reply_markup=await pm.menu(u))
        if cmd == "help":
            return await m.answer("Choose a module", reply_markup=cm.help_keys())
        pending = pm.pending.pop(u, None)
        if pending and not cmd:
            c, k = pending
            if k == "intro":
                return await m.answer(await captcha.solve(c, u, text))
            if k.startswith("/"):
                cmd = k[1:]
                arg = "" if text == "-" else text
            else:
                t.authorize(await t.role(c, u, fresh=True), "set")
                if k == "log_channel":
                    await t.check_channel(text, u)
                await db.settings(c, {k: text})
                await db.log(c, (u, m.from_user.full_name), "setting", reason=k)
                return await m.answer("Saved.")
        elif cmd == "connect":
            c = int(arg)
        else:
            link = await db.one("connections", user_id=u)
            if not link:
                return await m.answer(
                    f"Your ID · {u}\nChoose a group.", reply_markup=await pm.menu(u)
                )
            c = link["chat_id"]
        role = await t.role(c, u, fresh=True)
        if not role:
            raise PermissionError("Group administrator required.")
        g = await db.group(c)
        if cmd == "connect":
            await db.put("connections", user_id=u, chat_id=c)
            return await m.answer("Connected to " + g["title"])
    else:
        g = await db.group(c, m.chat.title)
        s = g["s"]
        if (
            m.new_chat_members
            or m.left_chat_member
            or m.new_chat_title
            or m.new_chat_photo
        ):
            if m.new_chat_title:
                await db.patch("groups", {"title": m.new_chat_title}, chat_id=c)
            if s.clean_service:
                await m.delete()
            return
        if m.sender_chat:
            role = "admin" if m.sender_chat.id == c and s.anon_admin else None
        else:
            role = await t.role(c, u, fresh=cmd in cm.COMMANDS and cmd not in cm.PUBLIC)
        if not role:
            if await locks.check(m, g, text) or not u or m.sender_chat:
                return
            at = time.monotonic()
            if s.slow_seconds and t.hours(t.local(s).hour, s.busy_start, s.busy_end):
                if busy.get((c, u), 0) > at:
                    return await m.delete()
                busy[c, u] = at + s.slow_seconds
            try:
                if await ai_mod.check(m, g, text):
                    return
            except ai_mod.ModelError as exc:
                await db.error(exc)
        if not m.edit_date:
            db.stats.count(
                c, "messages", m.from_user, community.award(c, u, s, time.monotonic())
            )
        else:
            return
        if cmd in ("start", "panel", "connect"):
            return await m.answer(
                f"Open @{(await t.bot.me()).username} privately and choose /connect {c}"
            )
        if cmd == "help":
            return await m.answer(locale(s).welcome, reply_markup=cm.help_keys())
        if "@admin" in text.lower().split():
            cmd = "report"
        if raw.lower() == "+rep":
            cmd = "rep"
    if private and cmd in ("panel", "start", "help", "connect"):
        return (
            await m.answer("Choose a module", reply_markup=cm.help_keys())
            if cmd == "help"
            else await m.answer("Manage your groups", reply_markup=await pm.menu(u))
        )
    if cmd in cm.COMMANDS:
        return await cm.command(m, g, cmd, arg, role)
    if not private:
        if raw.startswith("#") and not any(
            r["name"] == "get" for r in g["disabled_commands"]
        ):
            if await content.respond(m, g, text, raw[1:]):
                return
        if not await content.respond(m, g, text):
            await ai_mod.faq(m, g, text)


@router.callback_query()
async def callback(q: CallbackQuery):
    if not q.data or not q.message:
        return
    p = q.data.split(":")
    u = q.from_user.id
    c = q.message.chat.id
    result = ""
    if p[0] == "verify":
        result = (
            await captcha.solve(c, u, p[2], q.message.message_id)
            if int(p[1]) == u
            else "This verification belongs to another member."
        )
    elif p[0] == "enter":
        result = await community.enter(c, u, p[1])
    elif p[0] == "help":
        await q.message.answer(
            "  ".join("/" + x for x in cm.MODULES[p[1]].split()),
            reply_markup=cm.help_keys(),
        )
    elif q.message.chat.type == "private":
        if p[0] == "undo":
            result = await ai_mod.undo(p[1], (u, q.from_user.full_name))
        if p[0] in ("pm", "actions"):
            await pm.panel(q, p)
        if p[0] == "run":
            pm.pending[u] = (int(p[1]), "/" + p[2])
            await q.message.answer(
                f"Send the arguments for /{p[2]}, a dash for none, or /cancel."
            )
    await q.answer(result or None)


@router.error()
async def errors(event: ErrorEvent):
    e = event.exception
    q = event.update.callback_query
    m = event.update.message
    if isinstance(e, (ValueError, PermissionError)):
        msg = str(e)[:180]
    elif isinstance(e, t.TelegramForbiddenError):
        msg = "Check bot access and start the bot in private for direct messages."
    elif isinstance(e, t.TelegramBadRequest):
        msg = e.message[:180]
    else:
        msg = "Unable to complete this action. Please retry."
        await db.error(e)
    try:
        if q:
            await q.answer(msg, show_alert=True)
        elif m:
            await m.answer(msg)
        elif event.update.chat_member:
            await t.notify(event.update.chat_member.chat.id, msg)
        elif isinstance(e, (ValueError, PermissionError, t.TelegramBadRequest)):
            await db.error(e)
    except Exception as ex:
        await db.error(ex)
    return True
