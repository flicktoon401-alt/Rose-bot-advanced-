from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from . import config


def mini_app(chat_id=None, *, page=None):
    """Telegram only allows inline web_app buttons in private bot chats."""
    path = "/app" if chat_id is None else f"/app?group={chat_id}"
    if page in ("donate", "premium"):
        path = "/app?page=" + page
    return WebAppInfo(url=config.PANEL + path)


def button(text, value):
    if isinstance(value, WebAppInfo):
        return InlineKeyboardButton(text=str(text), web_app=value)
    if value.startswith(("https://", "http://", "tg://")):
        return InlineKeyboardButton(text=str(text), url=value)
    return InlineKeyboardButton(text=str(text), callback_data=value)


def keys(*rows):
    return InlineKeyboardMarkup(
        inline_keyboard=[[button(t, v) for t, v in row] for row in rows if row]
    )
