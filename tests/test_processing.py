from unittest.mock import AsyncMock
import pytest
from aiogram.types import User, Message, Chat, MessageEntity
from bot import db, config, utils as t
from bot.handlers import locks, community, content, moderation, pm_panel, commands


def user():
    return User(id=42, is_bot=False, first_name="Test")


@pytest.mark.asyncio
async def test_stats(monkeypatch):
    stats = db.Stats()
    rpc = AsyncMock(side_effect=[TimeoutError, [], []])
    monkeypatch.setattr(db, "rpc", rpc)
    for _ in range(3):
        stats.count(-100, "messages", user(), 2)
    stats.count(-100, "joins")
    with pytest.raises(TimeoutError):
        await stats.flush()
    stats.count(-100, "messages", user(), 1)
    await stats.flush()
    a, b, c = [x.kwargs for x in rpc.await_args_list]
    assert a == b and b["batch"] != c["batch"]
    row = a["rows_data"][0]
    assert row["messages"] == 3 and row["joins"] == 1 and len(row["people"]) == 1
    assert row["people"][0]["xp"] == 6 and sum(row["hours"].values()) == 3
    assert not stats.pending


def test_message_detection():
    text = "https://t.me/+join"
    m = Message(
        message_id=1,
        date=db.now(),
        chat=Chat(id=-1, type="supergroup"),
        from_user=user(),
        text=text,
        entities=[MessageEntity(type="url", offset=0, length=len(text))],
    )
    assert {"url", "invitelink"} <= locks.content(m, text, set())
    assert "url" not in locks.content(m, text, {"t.me"})


def test_cooldown():
    s = config.Settings()
    assert [community.award(-42, 100, s, at) for at in [0, 30, 61]] == [5, 0, 5]


def test_trigger_and_validation():
    assert t.trigger("Help, please!", "hi|help")
    assert not t.trigger("helpful", "hi|help")
    with pytest.raises(ValueError):
        content.validate("locks", content.Item(name="other"))


def test_keyboard():
    for i in range(9):
        kb = pm_panel.page(-1001234567890, config.Settings(), i)
        assert all(
            len(b.callback_data.encode()) <= 64
            for row in kb.inline_keyboard
            for b in row
            if b.callback_data
        )
    assert len(commands.COMMANDS) <= 100 and len(set(commands.COMMANDS)) == len(
        commands.COMMANDS
    )


@pytest.mark.asyncio
async def test_mod_protection(monkeypatch):
    monkeypatch.setattr(db, "group", AsyncMock(return_value={"s": config.Settings()}))
    monkeypatch.setattr(t, "role", AsyncMock(return_value="admin"))
    monkeypatch.setattr(t, "bot", user())
    with pytest.raises(PermissionError):
        await moderation.act(-1, 99, "warn", (1, "owner"))
