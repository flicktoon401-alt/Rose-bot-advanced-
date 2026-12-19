from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def keys(*rows):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=str(t),
                    **(
                        {"url": v}
                        if v.startswith(("https://", "http://", "tg://"))
                        else {"callback_data": v}
                    ),
                )
                for t, v in row
            ]
            for row in rows
            if row
        ]
    )
