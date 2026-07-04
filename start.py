from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

from database import db
from keyboards.reply import main_menu_keyboard, gender_keyboard, looking_for_keyboard, faculty_keyboard, back_to_menu_keyboard
from config import ADMIN_IDS, BOT_TOKEN

router = Router()


class RegisterStates(StatesGroup):
    waiting_photo = State()
    gender = State()
    looking_for = State()
    name = State()
    age = State()
    course = State()
    faculty = State()
    photo = State()
    about = State()


FACULTIES_LIST = [
    "Институт детства",
    "Институт инновационных образовательных практик",
    "Институт русского языка как иностранного",
    "Институт передовых информационных технологий",
    "Институт туризма и креативных индустрий",
    "Факультет естественных наук",
    "Факультет иностранных языков",
    "Факультет истории и права",
    "Факультет психологии",
    "Факультет русской филологии и документоведения",
    "Факультет технологий и бизнеса",
    "Факультет физической культуры",
    "Физико-математический факультет"
]


def cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отменить регистрацию")]],
        resize_keyboard=True
    )


# Хранилище ID сообщений пользователей для удаления
user_photo_messages = {}


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    
    user = await db.get_user_by_tg(tg_id)
    
    if not user:
        user = await db.create_user(tg_id)
    else:
        if not user["antetaaktivna"]:
            async with db.pool.acquire() as conn:
                await conn.execute(
                    "UPDATE Polzovateli SET AntetaAktivna = TRUE WHERE Id = $1",
                    user["id"]
                )
    
    is_verified = await db.is_user_verified(user["id"])
    profile = await db.get_profile(user["id"])
    
    if profile and profile["antetazapolnena"] and is_verified:
        await message.answer(
            "✅ Вы уже зарегистрированы!\n\n"
            "Ваша анкета снова активна и видна другим пользователям.",
            reply_markup=main_menu_keyboard()
        )
    elif not is_verified:
        pending_request = await db.get_moderation_request_by_user(user["id"])
        
        if pending_request:
            await message.answer(
                "⏳ Ваше фото на проверке у администратора.\n"
                "Пожалуйста, подождите. Вы получите уведомление после проверки.\n\n"
                "❌ Если хотите отменить регистрацию, нажмите кнопку ниже.",
                reply_markup=cancel_keyboard()
            )
        else:
            await message.answer(
                "🎓 ПОДТВЕРЖДЕНИЕ СТУДЕНЧЕСКОГО БИЛЕТА\n\n"
                "Для регистрации в боте отправьте селфи с открытым студенческим билетом.\n\n"
                "Фото должно быть чётким, чтобы мы могли проверить ваше обучение в ТГПУ.\n\n"
                "❌ Если хотите отменить регистрацию, нажмите кнопку ниже.",
                reply_markup=cancel_keyboard()
            )
            await state.set_state(RegisterStates.waiting_photo)
    else:
        await message.answer(
            "👋 Привет! Давай заполним анкету.\n\nВыбери свой пол:",
            reply_markup=gender_keyboard()
        )
        await state.set_state(RegisterStates.gender)


@router.message(F.text == "❌ Отменить регистрацию")
async def cancel_registration(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Регистрация отменена.\n"
        "Если передумаете, просто нажмите /start снова.",
        reply_markup=main_menu_keyboard()
    )


@router.message(RegisterStates.waiting_photo, F.photo)
async def process_student_card(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    
    if not user:
        user = await db.create_user(tg_id)
    
    photo_id = message.photo[-1].file_id
    
    # Сохраняем ID сообщения пользователя для последующего удаления
    user_photo_messages[user["id"]] = message.message_id
    
    await db.create_moderation_request(user["id"], photo_id)
    
    await message.answer(
        "⏳ Фото отправлено на проверку!\n\n"
        "Администратор проверит ваш студенческий билет.\n"
        "Обычно это занимает несколько минут.\n\n"
        "Вы получите уведомление после проверки.",
        reply_markup=cancel_keyboard()
    )
    
    # Отправляем фото всем администраторам
    for admin_id in ADMIN_IDS:
        try:
            admin_kb = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Принять", callback_data=f"approve_{user['id']}_{message.message_id}"),
                    InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{user['id']}_{message.message_id}")
                ]
            ])
            
            user_info = await message.bot.get_chat(tg_id)
            username = f"@{user_info.username}" if user_info.username else f"ID: {tg_id}"
            
            await message.bot.send_photo(
                chat_id=admin_id,
                photo=photo_id,
                caption=f"📋 НОВЫЙ ЗАПРОС НА ВЕРИФИКАЦИЮ\n\n"
                        f"Пользователь: {username}\n"
                        f"Telegram ID: {tg_id}\n\n"
                        f"Статус: ожидает проверки",
                reply_markup=admin_kb
            )
        except Exception as e:
            print(f"Не удалось отправить админу {admin_id}: {e}")
    
    await state.clear()


@router.message(RegisterStates.waiting_photo)
async def process_student_card_invalid(message: Message, state: FSMContext):
    await message.answer(
        "❌ Пожалуйста, отправьте ФОТО студенческого билета.\n\n"
        "Сделайте селфи с открытым студенческим билетом и отправьте его сюда."
    )


@router.callback_query(lambda c: c.data.startswith("approve_"))
async def approve_request(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ У вас нет прав для этого действия", show_alert=True)
        return
    
    parts = callback.data.split("_")
    user_id = int(parts[1])
    user_msg_id = int(parts[2])
    
    request = await db.get_moderation_request_by_user(user_id)
    
    if not request:
        await callback.answer("❌ Запрос уже обработан или не найден", show_alert=True)
        try:
            await callback.message.delete()
        except:
            pass
        return
    
    user_db_id = await db.approve_moderation(request["id"], callback.from_user.id)
    
    if user_db_id:
        from aiogram import Bot
        bot = Bot(token=BOT_TOKEN)
        
        user = await db.get_user_by_id(user_id)
        if user:
            try:
                # Удаляем сообщение с фото у пользователя
                try:
                    await bot.delete_message(
                        chat_id=user["telegramid"],
                        message_id=user_msg_id
                    )
                except Exception as e:
                    print(f"Не удалось удалить сообщение у пользователя: {e}")
                
                # Отправляем уведомление пользователю
                await bot.send_message(
                    chat_id=user["telegramid"],
                    text="✅ ВАШ СТУДЕНЧЕСКИЙ БИЛЕТ ОДОБРЕН!\n\n"
                         "Теперь вы можете продолжить регистрацию.\n\n"
                         "Нажмите /start, чтобы начать заполнять анкету."
                )
            except Exception as e:
                print(f"Не удалось уведомить пользователя: {e}")
        
        await bot.session.close()
    
    await callback.answer("✅ Запрос одобрен")
    
    # Удаляем сообщение у админа
    try:
        await callback.message.delete()
    except:
        pass


@router.callback_query(lambda c: c.data.startswith("reject_"))
async def reject_request(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ У вас нет прав для этого действия", show_alert=True)
        return
    
    parts = callback.data.split("_")
    user_id = int(parts[1])
    user_msg_id = int(parts[2])
    
    request = await db.get_moderation_request_by_user(user_id)
    
    if not request:
        await callback.answer("❌ Запрос уже обработан или не найден", show_alert=True)
        try:
            await callback.message.delete()
        except:
            pass
        return
    
    await db.reject_moderation(request["id"], callback.from_user.id)
    
    from aiogram import Bot
    bot = Bot(token=BOT_TOKEN)
    
    user = await db.get_user_by_id(user_id)
    if user:
        try:
            # Удаляем сообщение с фото у пользователя
            try:
                await bot.delete_message(
                    chat_id=user["telegramid"],
                    message_id=user_msg_id
                )
            except Exception as e:
                print(f"Не удалось удалить сообщение у пользователя: {e}")
            
            # ID администратора (кто нажал кнопку)
            admin_id = callback.from_user.id
            
            # КЛИКАБЕЛЬНАЯ ССЫЛКА НА АДМИНИСТРАТОРА
            admin_link = f'<a href="tg://user?id={admin_id}">администратору</a>'
            
            # Отправляем уведомление пользователю с ссылкой
            await bot.send_message(
                chat_id=user["telegramid"],
                text=f"❌ <b>ВАШ СТУДЕНЧЕСКИЙ БИЛЕТ НЕ ОДОБРЕН.</b>\n\n"
                     f"Возможно, фото было нечётким или билет не принадлежит ТГПУ.\n\n"
                     f"Если вы считаете, что это ошибка, свяжитесь с {admin_link}.\n\n"
                     f"Чтобы попробовать снова, нажмите /start и отправьте новое фото.",
                parse_mode="HTML",
                disable_web_page_preview=True
            )
        except Exception as e:
            print(f"Не удалось уведомить пользователя: {e}")
    
    await bot.session.close()
    
    await callback.answer("❌ Запрос отклонён")
    
    # Удаляем сообщение у админа
    try:
        await callback.message.delete()
    except:
        pass


# ========== ОСТАЛЬНЫЕ ФУНКЦИИ РЕГИСТРАЦИИ ==========

@router.callback_query(RegisterStates.gender, F.data.startswith("gender_"))
async def process_gender(callback: CallbackQuery, state: FSMContext):
    gender = "Парень" if callback.data == "gender_male" else "Девушка"
    await state.update_data(gender=gender)
    await callback.message.edit_text("Кого ты ищешь?", reply_markup=looking_for_keyboard())
    await state.set_state(RegisterStates.looking_for)
    await callback.answer()


@router.callback_query(RegisterStates.looking_for, F.data.startswith("looking_"))
async def process_looking_for(callback: CallbackQuery, state: FSMContext):
    looking = callback.data.replace("looking_", "")
    await state.update_data(looking_for=looking)
    await callback.message.edit_text("Как тебя зовут?")
    await state.set_state(RegisterStates.name)
    await callback.answer()


@router.message(RegisterStates.name)
async def process_name(message: Message, state: FSMContext):
    if len(message.text) < 2:
        await message.answer("❌ Имя слишком короткое. Напиши ещё раз:")
        return
    await state.update_data(name=message.text)
    await message.answer("Сколько тебе лет?")
    await state.set_state(RegisterStates.age)


@router.message(RegisterStates.age)
async def process_age(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Напиши число, например: 19")
        return
    age = int(message.text)
    await state.update_data(age=age)
    await message.answer("На каком ты курсе?")
    await state.set_state(RegisterStates.course)


@router.message(RegisterStates.course)
async def process_course(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Напиши число от 1 до 6")
        return
    course = int(message.text)
    if course < 1 or course > 6:
        await message.answer("❌ Курс должен быть от 1 до 6")
        return
    await state.update_data(course=course)
    await message.answer("Выбери свой факультет:", reply_markup=faculty_keyboard())
    await state.set_state(RegisterStates.faculty)


@router.callback_query(RegisterStates.faculty, F.data.startswith("fac_"))
async def process_faculty(callback: CallbackQuery, state: FSMContext):
    faculty_index = int(callback.data.split("_")[1])
    faculty_name = FACULTIES_LIST[faculty_index]
    
    faculty_id = await db.get_faculty_id_by_name(faculty_name)
    
    if not faculty_id:
        async with db.pool.acquire() as conn:
            faculty_id = await conn.fetchval(
                "INSERT INTO Facultety (Nazvanie) VALUES ($1) ON CONFLICT DO NOTHING RETURNING Id",
                faculty_name
            )
    
    await state.update_data(faculty_id=faculty_id, faculty=faculty_name)
    await callback.message.edit_text("Отправь своё фото\n(1 фото)")
    await state.set_state(RegisterStates.photo)
    await callback.answer()


@router.message(RegisterStates.photo, F.photo)
async def process_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(photo=photo_id)
    await message.answer("Расскажи о себе (или напиши /skip)", reply_markup=back_to_menu_keyboard())
    await state.set_state(RegisterStates.about)


@router.message(RegisterStates.photo)
async def process_photo_invalid(message: Message):
    await message.answer("❌ Отправь фото, пожалуйста")


@router.message(RegisterStates.about)
async def process_about(message: Message, state: FSMContext):
    about = message.text if message.text != "/skip" else None
    
    data = await state.get_data()
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    
    # СОХРАНЯЕМ АНКЕТУ С ПОЛЕМ GENDER
    await db.save_profile(
        user_id=user["id"],
        name=data["name"],
        age=data["age"],
        course=data["course"],
        faculty_id=data["faculty_id"],
        photo_url=data["photo"],
        about=about,
        gender=data.get("gender")  # ← ДОБАВЛЕНО
    )
    
    await message.answer("✅ Анкета заполнена! Спасибо 😊", reply_markup=main_menu_keyboard())
    await state.clear()