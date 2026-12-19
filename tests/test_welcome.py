import re
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.types import CallbackQuery, Chat, Message, User

from bot import db, config, utils
from bot.handlers import callback, guide, message, pm_panel


@pytest.fixture
def session(monkeypatch):
    import secrets

    bot = Bot("23456:" + secrets.token_hex(24))
    calls = []

    async def capture(bot, method, **kwargs):
        calls.append(method)
        return True

    monkeypatch.setattr(bot.session, "make_request", capture)
    monkeypatch.setattr(
        bot, "me", AsyncMock(return_value=SimpleNamespace(username="YukiTestBot"))
    )
    monkeypatch.setattr(utils, "bot", bot)
    monkeypatch.setattr(db, "put", AsyncMock())
    monkeypatch.setattr(config, "PANEL", "https://panel.example.com")
    monkeypatch.setattr(pm_panel, "pending", {})
    monkeypatch.setattr(pm_panel, "groups", AsyncMock(return_value=[]))
    return bot, calls


def incoming(bot, text, private=True):
    return Message(
        message_id=10,
        date=db.now(),
        text=text,
        from_user=User(id=11, is_bot=False, first_name="A & <B>"),
        chat=Chat(
            id=11 if private else -10011,
            type="private" if private else "supergroup",
            title="Team <News>",
        ),
    ).as_(bot)


def buttons(method):
    return [b for row in method.reply_markup.inline_keyboard for b in row]


@pytest.mark.asyncio
async def test_start(session):
    bot, calls = session
    pm_panel.pending[11] = (-3, "welcome")
    await message(incoming(bot, "/start"))
    welcome = calls[-1]
    assert welcome.parse_mode == "HTML"
    assert "A &amp; &lt;B&gt;" in welcome.text and "Yuki" in welcome.text
    assert all(
        "/" + x in welcome.text for x in ["help", "panel", "setup", "dashboard", "id"]
    )
    links = buttons(welcome)
    assert not any("Pro" in b.text or "Donate" in b.text for b in links)
    assert links[0].url.startswith("https://t.me/YukiTestBot?startgroup=")
    assert links[-1].web_app.url == config.PANEL + "/app" and links[-1].url is None
    assert {b.callback_data for b in links if b.callback_data} == {
        "guide:help",
        "guide:setup",
        "guide:groups",
    }
    assert not pm_panel.pending
    pm_panel.groups.assert_not_awaited()


@pytest.mark.asyncio
async def test_private_navigation(session):
    bot, calls = session
    m = incoming(bot, "/start")
    for data, fragment in [
        ("guide:help", "command guide"),
        ("help:Moderation", "/tmute 30m"),
        ("guide:setup", "Delete messages"),
        ("guide:groups", "No groups connected"),
        ("guide:home", "Welcome, A &amp;"),
    ]:
        query = CallbackQuery(
            id="a", data=data, chat_instance="t", message=m, from_user=m.from_user
        ).as_(bot)
        await callback(query)
        assert (
            calls[-2].__api_method__ == "editMessageText" and fragment in calls[-2].text
        )
        assert calls[-1].__api_method__ == "answerCallbackQuery"
    pm_panel.groups.return_value = [dict(title="Group A", chat_id=-1002)]
    await message(incoming(bot, "/panel"))
    assert buttons(calls[-1])[0].callback_data == "pm:-1002:0"


@pytest.mark.asyncio
async def test_group_start_and_help(session, monkeypatch):
    bot, calls = session
    monkeypatch.setattr(
        db,
        "group",
        AsyncMock(return_value={"s": config.Settings(), "disabled_commands": []}),
    )
    monkeypatch.setattr(utils, "role", AsyncMock(return_value="admin"))
    monkeypatch.setattr(db, "stats", db.Stats())
    await message(incoming(bot, "/start@YukiTestBot setup", False))
    assert "Team &lt;News&gt;" in calls[-1].text
    assert "/rules" in calls[-1].text
    await message(incoming(bot, "/help tmute", False))
    assert "/tmute 30m" in calls[-1].text
    assert all(b.callback_data == "guide:help" for b in buttons(calls[-1]))
    pm_panel.groups.assert_not_awaited()


@pytest.mark.asyncio
async def test_intro_link_still_opens_verification(session, monkeypatch):
    bot, calls = session
    monkeypatch.setattr(db, "one", AsyncMock(return_value={"stage": "intro"}))
    monkeypatch.setattr(
        db,
        "group",
        AsyncMock(
            return_value={"s": config.Settings(intro_question="What brings you here?")}
        ),
    )
    await message(incoming(bot, "/start intro_10023"))
    assert calls[-1].text == "What brings you here?"
    assert pm_panel.pending[11] == (-10023, "intro")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("command", "fragment"),
    [
        ("/help /warn", "/warn Repeated"),
        ("/commands", "command guide"),
        ("/setup", "Pin messages"),
        ("/dashboard", "Mini App"),
        ("/help unknown", "couldn’t find"),
    ],
)
async def test_shortcuts(session, command, fragment):
    bot, calls = session
    await message(incoming(bot, command))
    assert fragment in calls[-1].text


def test_reference_covers_telegram_menu():
    assert set(guide.DESCRIPTIONS) == set(guide.COMMANDS)
    for name, description in guide.DESCRIPTIONS.items():
        assert re.fullmatch("[a-z0-9_]{1,32}", name) and 1 <= len(description) <= 256
        assert description in guide.help_page(name)[0]
    for topic in guide.TOPICS:
        text, kb = guide.reference(topic)
        assert len(text) < 4096
        assert all(
            len(b.callback_data.encode()) <= 64
            for row in kb.inline_keyboard
            for b in row
        )


@pytest.mark.asyncio
async def test_owner_menu(session, monkeypatch):
    bot, calls = session
    monkeypatch.setattr(config, "OWNER", 123)
    monkeypatch.setattr(
        db,
        "rpc",
        AsyncMock(
            return_value={"users": 5, "groups": [{"active": True, "messages": 42}]}
        ),
    )
    await message(incoming(bot, "/owner"))
    assert "Only the bot owner" in calls[-1].text
    db.rpc.assert_not_awaited()
    monkeypatch.setattr(config, "OWNER", 11)
    await message(incoming(bot, "/start"))
    assert buttons(calls[-1])[0].callback_data == "owner:open"
    await message(incoming(bot, "/owner"))
    assert "42" in calls[-1].text
    assert buttons(calls[-1])[0].url == config.PANEL + "/owner"
    for private, uid in [(False, 11), (True, 12)]:
        m = incoming(bot, "/start", private)
        q = CallbackQuery(
            id="10",
            chat_instance="11",
            from_user=m.from_user.model_copy(update={"id": uid}),
            message=m,
            data="owner:open",
        ).as_(bot)
        await callback(q)
        assert calls[-1].show_alert
    db.rpc.assert_awaited_once_with("global_stats")


@pytest.mark.asyncio
async def test_mini_entry_points(session):
    from bot.keyboards import mini_app

    bot, calls = session
    await message(incoming(bot, "/dashboard"))
    launch = buttons(calls[-1])[0]
    assert not launch.url and launch.web_app.url == config.PANEL + "/app"
    await message(incoming(bot, "/panel"))
    assert any(
        b.web_app and b.web_app.url == config.PANEL + "/app" for b in buttons(calls[-1])
    )
    assert mini_app(-10015).url == config.PANEL + "/app?group=-10015"
    assert not any(
        b.web_app
        for b in guide.private_link("dashboard", "YukiTestBot")[1].inline_keyboard[0]
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["premium", "donate"])
async def test_store_deep_links_are_opt_in(session, name):
    bot, calls = session
    assert name not in guide.DESCRIPTIONS
    await message(incoming(bot, "/start " + name))
    assert buttons(calls[-1])[0].web_app.url == config.PANEL + "/app?page=" + name
