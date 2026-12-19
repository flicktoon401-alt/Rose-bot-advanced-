import asyncio
import secrets
from unittest.mock import AsyncMock
import httpx
import pytest
from aiogram import Bot
from aiogram.types import Message, Chat, User
from bot import db, config, utils as t
from bot.handlers import message, captcha, commands
from bot.main import retry


@pytest.mark.asyncio
async def test_supabase_roundtrip(monkeypatch):
    c = -100007
    state = {"chat_id": c, "settings": {}, "title": "Community"}

    def rest(req):
        assert req.headers["apikey"] == config.KEY
        if req.method == "PATCH":
            import json

            state.update(json.loads(req.content))
        if req.url.params.get("select"):
            return httpx.Response(200, json=[{k: [] for k in config.TABLES}])
        return httpx.Response(200, json=[state])

    monkeypatch.setattr(config, "URL", "https://project.example")
    monkeypatch.setattr(config, "KEY", secrets.token_urlsafe())
    async with httpx.AsyncClient(transport=httpx.MockTransport(rest)) as client:
        monkeypatch.setattr(db, "client", client)
        g = await db.group(c)
        assert g["s"].warn_limit == 3
        event = asyncio.Event()
        db.subscribers[c].add(event)
        await db.settings(c, {"warn_limit": 5})
        assert event.is_set()
        db.subscribers[c].clear()
        assert (await db.group(c))["s"].warn_limit == 5
        db.invalidate(c)


@pytest.mark.asyncio
async def test_dispatch_warning_escalation(monkeypatch):
    c = -100015
    actor = User(id=51, is_bot=False, first_name="Admin")
    bot = Bot("12345:" + secrets.token_hex(24))
    bot.session.middleware(retry)
    requests = []

    async def make_request(bot, method, **kwargs):
        requests.append(method)
        return True

    monkeypatch.setattr(bot.session, "make_request", make_request)
    monkeypatch.setattr(t, "bot", bot)
    monkeypatch.setattr(t, "require", AsyncMock())

    async def role(c, u, **kwargs):
        return "admin" if u == actor.id else None

    monkeypatch.setattr(t, "role", role)
    g = {"chat_id": c, "s": config.Settings(warn_mode="tmute"), "disabled_commands": []}
    monkeypatch.setattr(db, "group", AsyncMock(return_value=g))
    for name in ["log", "patch", "put", "one"]:
        monkeypatch.setattr(db, name, AsyncMock())
    monkeypatch.setattr(db, "rpc", AsyncMock(return_value=3))
    m = Message(
        message_id=1,
        date=db.now(),
        from_user=actor,
        chat=Chat(id=c, type="supergroup"),
        text="/warn 88 abuse",
    ).as_(bot)
    await message(m)
    assert [r.__api_method__ for r in requests] == ["restrictChatMember", "sendMessage"]
    assert requests[0].user_id == 88 and not requests[0].permissions.can_send_messages
    assert (requests[0].until_date - db.now()).total_seconds() > 3590
    assert db.log.await_count == 2
    await bot.session.close()


@pytest.mark.asyncio
async def test_captcha_bound_to_message(monkeypatch):
    row = {
        "expires_at": t.after(180).isoformat(),
        "stage": "captcha",
        "answer": "8",
        "message_id": 88,
    }
    monkeypatch.setattr(db, "one", AsyncMock(return_value=row))
    monkeypatch.setattr(db, "group", AsyncMock(return_value={"s": config.Settings()}))
    monkeypatch.setattr(t, "bot", AsyncMock())
    monkeypatch.setattr(captcha, "advance", AsyncMock())
    assert await captcha.solve(-2, 3, "8", 11) == "Try again"
    assert await captcha.solve(-2, 3, "6", 88) == "Try again"
    captcha.advance.assert_not_called()
    assert await captcha.solve(-2, 3, "8", 88) == "Accepted"
    captcha.advance.assert_awaited_once()


@pytest.mark.asyncio
async def test_backup_blocks_unknown_fields(monkeypatch):
    monkeypatch.setattr(db, "rpc", AsyncMock())
    with pytest.raises(ValueError):
        await commands.restore(-1, {"settings": {"role": "owner"}}, 5)
    with pytest.raises(ValueError):
        await commands.restore(
            -1, {"settings": {}, "locks": [{"name": "unrecognized"}]}, 5
        )
    db.rpc.assert_not_awaited()


@pytest.mark.asyncio
async def test_login_admin_cache_and_ai_bypass(monkeypatch):
    from bot.handlers import ai_mod
    from types import SimpleNamespace

    admin = SimpleNamespace(
        user=User(id=515, is_bot=False, first_name="Ana"), status="administrator"
    )
    bot = AsyncMock()
    bot.get_chat_administrators.return_value = [admin]
    monkeypatch.setattr(t, "bot", bot)
    monkeypatch.setattr(db, "group", AsyncMock(return_value={"group_roles": []}))
    monkeypatch.setattr(config, "GEMINI", secrets.token_hex(16))
    monkeypatch.setattr(ai_mod, "ask", AsyncMock())
    c = -100552
    assert await t.role(c, 515, web=True) == "admin"
    assert not await t.role(c, 987, web=True)
    bot.get_chat_administrators.assert_awaited_once()
    m = SimpleNamespace(chat=SimpleNamespace(id=c), from_user=admin.user)
    assert not await ai_mod.check(
        m, {"s": config.Settings(ai_moderation=True)}, "hello"
    )
    ai_mod.ask.assert_not_awaited()
    bot.get_chat_administrators.return_value = []
    assert not await t.role(c, 515, web=True, fresh=True)
    t.admins.pop(c, None)


@pytest.mark.asyncio
async def test_startup_registers_commands(monkeypatch):
    from bot import main
    from aiogram import Router

    bot = AsyncMock()
    monkeypatch.setattr(main, "router", Router())
    monkeypatch.setattr(config, "PANEL", "https://panel.example.org")

    async def poll(*args, **kwargs):
        raise asyncio.CancelledError()

    monkeypatch.setattr(main.Dispatcher, "start_polling", poll)
    with pytest.raises(asyncio.CancelledError):
        await main.poll(bot)
    button = bot.set_chat_menu_button.await_args.kwargs["menu_button"]
    assert button.web_app.url == config.PANEL + "/app"
    assert button.text == "Open Yuki"
    registered = bot.set_my_commands.await_args.args[0]
    assert {x.command for x in registered} == set(commands.COMMANDS)
    bot.set_my_short_description.assert_awaited_once()
    bot.set_my_description.assert_awaited_once()
