import asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database import init_db
from handlers import start_handler, accounts_handler, story_sender_handler
from bot_commands import set_bot_commands


async def main():
    init_db()

    storage = MemoryStorage()
    default_properties = DefaultBotProperties(parse_mode="HTML")
    bot = Bot(token=BOT_TOKEN, default=default_properties)
    dp = Dispatcher(storage=storage)

    dp.include_router(start_handler.router)
    dp.include_router(accounts_handler.router)
    dp.include_router(story_sender_handler.router)

    await set_bot_commands(bot)
    await bot.delete_webhook(drop_pending_updates=True)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())