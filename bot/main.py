import asyncio
import contextlib
import logging
import os
import time

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import BotCommand, MenuButtonWebApp
from .keyboards import mini_app

from . import billing, config, db, utils
from .handlers import router, scheduler
from .handlers.guide import DESCRIPTIONS

online = False
last_poll = 0.0


async def retry(make_request, bot, method):
    global last_poll
    for attempt in range(4):
        try:
            result = await make_request(bot, method)
            if method.__api_method__ == "getUpdates":
                last_poll = time.monotonic()
            return result
        except TelegramRetryAfter as e:
            if attempt == 3:
                raise
            await asyncio.sleep(e.retry_after + 1)


async def poll(bot):
    global online, last_poll
    dp = Dispatcher()
    dp.include_router(router)
    while True:
        try:
            await bot.delete_webhook(drop_pending_updates=False)
            await bot.set_my_commands(
                [
                    BotCommand(command=name, description=description)
                    for name, description in DESCRIPTIONS.items()
                ]
            )
            await bot.set_my_description(
                "Yuki helps you moderate your Telegram groups, welcome members, and track activity. Tap Start for a setup guide and command examples."
            )
            await bot.set_my_short_description(
                "Community moderation, automation and analytics for Telegram groups."
            )
            try:
                await bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(text="Open Yuki", web_app=mini_app())
                )
            except Exception as exc:
                # The private inline buttons work independently of the menu.
                await db.error(exc)
            online = True
            last_poll = time.monotonic()
            await dp.start_polling(
                bot,
                handle_signals=False,
                close_bot_session=False,
                tasks_concurrency_limit=50,
            )
        except Exception as e:
            await db.error(e)
        finally:
            online = False
        await asyncio.sleep(10)


async def main():
    from api.app import app
    from api.routes.broadcast import deliver

    if not all(
        [
            config.TOKEN,
            config.OWNER,
            config.KEY,
            config.URL,
            config.PANEL.startswith("https://"),
            len(config.SECRET) >= 32,
        ]
    ):
        raise SystemExit("Check environment variables against .env.example")
    bot = utils.bot = Bot(config.TOKEN)
    bot.session.middleware(retry)
    app.state.polling = lambda: online and time.monotonic() - last_poll < 90
    tasks = [
        asyncio.create_task(coro)
        for coro in (
            poll(bot),
            scheduler.repeat(scheduler.jobs, 10),
            scheduler.repeat(scheduler.minute, 60),
            scheduler.repeat(deliver, 5),
            scheduler.repeat(billing.reconcile, 45),
            scheduler.repeat(billing.recover_stars, 180),
        )
    ]
    try:
        await uvicorn.Server(
            uvicorn.Config(
                app,
                host="0.0.0.0",
                port=int(os.getenv("PORT", "10000")),
                access_log=False,
            )
        ).serve()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(db.stats.flush(), 10)
        await db.client.aclose()
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main())
