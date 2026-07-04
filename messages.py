from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command

router = Router()


@router.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "📋 <b>Доступные команды:</b>\n\n"
        "/start - Начать работу\n"
        "/anceta - Моя анкета\n"
        "/help - Справка\n\n"
        "Используйте кнопки меню для навигации.",
        parse_mode="HTML"
    )


@router.message(Command("hi"))
async def unknown_command(message: Message):
    await message.answer(
        "🤖 Используйте /start для начала работы.\n"
        "Или воспользуйтесь кнопками меню."
    )


@router.message(F.text)
async def handle_other_text(message: Message):
    await message.answer(
        "📌 Используйте кнопки меню или команду /start\n"
        "Если вы уже зарегистрированы, нажмите '👥 Смотреть анкеты'."
    )