import time

from aiogram import Router
from aiogram.types import CallbackQuery, ErrorEvent, Message, LinkPreviewOptions

from .. import billing, config, db
from ..keyboards import keys, mini_app
from .. import premium
from .. import utils as t
from . import ai_mod, captcha, community, content, events, guide, locks
from . import commands as cm
from . import pm_panel as pm

router = Router()
router.pre_checkout_query.register(billing.approve)
router.my_chat_member.register(events.membership)
router.chat_member.register(events.membership)
busy = {}


async def private_page(user, section, arg=""):
    if section in ("help", "commands"):
        return guide.help_page(arg)
    if section in ("donate", "premium"):
        donation = section == "donate"
        return (
            "<b>Support Yuki</b>\n\nSend a voluntary Stars donation and see the top supporters. Donations do not include a Pro pass."
            if donation
            else "<b>Yuki Pro</b>\n\nSee plans and unlock premium tools for your account.",
            keys(
                [
                    (
                        "⭐ Donate Stars" if donation else "View plans",
                        mini_app(page=section),
                    )
                ]
            ),
        )
    if section == "dashboard":
        return guide.dashboard()
    if section in ("panel", "connect", "groups"):
        return await pm.picker(user.id, (await t.bot.me()).username)
    username = (await t.bot.me()).username
    if section == "setup":
        return guide.setup(username)
    text, keyboard = guide.welcome(user.first_name, username)
    if user.id == config.OWNER:
        keyboard.inline_keyboard.insert(
            0, keys([("👑 Super Admin Panel", "owner:open")]).inline_keyboard[0]
        )
    return text, keyboard


async def display(m, page, edit=False):
    text, keyboard = page
    send = m.edit_text if edit else m.answer
    return await send(
        text,
        parse_mode="HTML",
        reply_markup=keyboard,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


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
        if m.successful_payment or m.refunded_payment:
            return await billing.receipt(m)
        if cmd == "paysupport":
            if not arg:
                return await m.answer(
                    "Send /paysupport followed by your Yuki order ID and a short description. Do not include passwords, card numbers or wallet keys."
                )
            await db.log(
                None,
                (u, m.from_user.full_name),
                "payment_support",
                target=u,
                reason=arg[:500],
            )
            return await m.answer(
                "Your request was recorded for the bot owner. Keep your order ID for reference."
            )
        await db.put("bot_users", user_id=u, name=m.from_user.full_name)
        if cmd == "owner" or (cmd == "start" and arg == "owner"):
            if u != config.OWNER:
                return await m.answer("Only the bot owner can open this panel.")
            pm.pending.pop(u, None)
            return await display(m, await pm.owner_panel())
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
        if cmd in guide.NAVIGATION and (cmd != "connect" or not arg):
            if cmd in ("start", "panel", "connect"):
                pm.pending.pop(u, None)
            section = (
                arg
                if cmd == "start"
                and arg in ("donate", "premium", "setup", "panel", "dashboard", "help")
                else cmd
            )
            return await display(
                m,
                await private_page(m.from_user, section, "" if cmd == "start" else arg),
            )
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
                await premium.settings(u, [k])
                await db.settings(c, {k: text})
                await db.log(c, (u, m.from_user.full_name), "setting", reason=k)
                return await m.answer("Saved.")
        elif cmd == "connect":
            c = int(arg)
        else:
            link = await db.one("connections", user_id=u)
            if not link:
                return await display(m, await private_page(m.from_user, "groups"))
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
        if cmd in guide.NAVIGATION:
            if any(r["name"] == cmd for r in g["disabled_commands"]):
                return
            if cmd in ("help", "commands"):
                return await display(m, guide.help_page(arg, private=False))
            username = (await t.bot.me()).username
            if cmd == "start":
                return await display(m, guide.group_start(m.chat.title, username))
            return await display(m, guide.private_link(cmd, username))
        if "@admin" in text.lower().split():
            cmd = "report"
        if raw.lower() == "+rep":
            cmd = "rep"
    if private and cmd in guide.NAVIGATION:
        return await display(m, await private_page(m.from_user, cmd, arg))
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
    if q.data == "owner:open":
        if q.message.chat.type != "private" or u != config.OWNER:
            return await q.answer("Owner access required.", show_alert=True)
        pm.pending.pop(u, None)
        await q.answer()
        return await display(q.message, await pm.owner_panel(), edit=True)
    if p[0] == "verify":
        result = (
            await captcha.solve(c, u, p[2], q.message.message_id)
            if int(p[1]) == u
            else "This verification belongs to another member."
        )
    elif p[0] == "enter":
        result = await community.enter(c, u, p[1])
    elif p[0] in ("guide", "help") and len(p) == 2:
        private = q.message.chat.type == "private"
        section = p[1]
        if p[0] == "help" and section in guide.TOPICS:
            page = guide.reference(section, private)
        elif section == "help":
            page = guide.index(private)
        elif private and section in ("home", "groups", "setup"):
            pm.pending.pop(u, None)
            page = await private_page(q.from_user, section)
        else:
            return await q.answer("Open Yuki in private to continue.")
        await display(q.message, page, edit=True)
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
            if isinstance(e, premium.Locked):
                target = (
                    mini_app(page="premium")
                    if m.chat.type == "private"
                    else f"https://t.me/{(await t.bot.me()).username}?start=premium"
                )
                await m.answer(msg, reply_markup=keys([("View Yuki Pro", target)]))
            else:
                await m.answer(msg)
        elif event.update.chat_member:
            await t.notify(event.update.chat_member.chat.id, msg)
        elif isinstance(e, (ValueError, PermissionError, t.TelegramBadRequest)):
            await db.error(e)
    except Exception as ex:
        await db.error(ex)
    return True
