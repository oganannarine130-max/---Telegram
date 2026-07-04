from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message

from database import db
from keyboards.reply import main_menu_keyboard

router = Router()


@router.message(Command("anceta"))
@router.message(F.text == "📋 Моя анкета")
async def show_my_profile(message: Message):
    tg_id = message.from_user.id
    
    user = await db.get_user_by_tg(tg_id)
    if not user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    
    profile = await db.get_profile(user["id"])
    
    if not profile or not profile["antetazapolnena"]:
        await message.answer("❌ Анкета не заполнена. Используйте /start", reply_markup=main_menu_keyboard())
        return
    
    text = f"""📋 **Ваша анкета:**

Имя: {profile['imya']}
Возраст: {profile['vozrast']}
Курс: {profile['kurs']}
Факультет: {profile['facultetnazvanie'] or 'Не указан'}
О себе: {profile['osele'] or 'Не указано'}"""
    
    if profile['ssilkanafoto']:
        await message.answer_photo(
            photo=profile['ssilkanafoto'],
            caption=text,
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )
    else:
        await message.answer(
            text,
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )


@router.message(F.text == "✏️ Редактировать анкету")
async def edit_profile(message: Message):
    # Помечаем анкету как незаполненную и отправляем на перерегистрацию
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    
    if user:
        async with db.pool.acquire() as conn:
            await conn.execute(
                "UPDATE Antety SET AntetaZapolnena = FALSE WHERE PolzovatelId = $1",
                user["id"]
            )
    
    await message.answer(
        "🔄 Для редактирования анкеты используйте /start и заполните анкету заново.\n"
        "Все старые данные будут перезаписаны."
    )


@router.message(F.text == "🔴 Отключить анкету")
async def disable_profile(message: Message):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    
    if not user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    
    await db.deactivate_profile(user["id"])
    
    await message.answer(
        "🔴 Анкета отключена.\n"
        "Другие пользователи больше не видят вашу анкету.\n\n"
        "✅ Чтобы снова стать видимым, просто нажмите /start\n"
        "Ваша анкета будет реактивирована без потери данных.",
        reply_markup=main_menu_keyboard()
    )


@router.message(F.text == "🔄 Сбросить просмотры")
async def reset_views(message: Message):
   
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    
    if not user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    
    # Очищаем список пропущенных анкет
    await db.clear_skips(user["id"])
    
    # Удаляем все лайки и дизлайки, отправленные пользователем
    async with db.pool.acquire() as conn:
        await conn.execute("DELETE FROM Layki WHERE OtPolzovatelyaId = $1", user["id"])
    
    await message.answer(
        "✅ **История просмотров полностью сброшена!**\n\n",
     
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )