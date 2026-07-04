import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

# from config import BOT_TOKEN   ← закомментируй или удали эту строку
from database import db
from handlers import start, profile, search, messages

logging.basicConfig(level=logging.INFO)

# Токен прямо здесь
BOT_TOKEN = "8692574929:AAGPzaw37nol8e2gCXwQH7DRbE-De88kszA"

bot = Bot(token=BOT_TOKEN)
search.set_bot(bot)

dp = Dispatcher()

dp.include_router(start.router)
dp.include_router(profile.router)
dp.include_router(search.router)
dp.include_router(messages.router)

async def set_commands():
    commands = [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="anceta", description="Моя анкета"),
    ]
    await bot.set_my_commands(commands)

async def main():
    await db.connect()
    await set_commands()
    print("✅ Бот запущен с PostgreSQL")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())