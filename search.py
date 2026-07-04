from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton

from database import db
from keyboards.reply import search_keyboard, main_menu_keyboard

router = Router()

bot = None

def set_bot(bot_instance):
    global bot
    bot = bot_instance

user_current_target = {}
pending_likes = {}
pending_messages = {}


class SearchState(StatesGroup):
    viewing = State()
    messaging = State()
    viewing_like = State()


def like_reply_keyboard():
    """Клавиатура для уведомления о лайке"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👀"),   # показать лайк
             KeyboardButton(text="👎")],  # пропустить
            [KeyboardButton(text="🏠")]
        ],
        resize_keyboard=True
    )


def respond_keyboard():
    """Клавиатура для ответа на показанную анкету"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❤️")],  # ответить взаимностью
            [KeyboardButton(text="👎")],  # отклонить
            [KeyboardButton(text="🏠")]
        ],
        resize_keyboard=True
    )


def format_profile_text(profile):
    text = f"""👤 <b>{profile['imya']}</b>, {profile['vozrast']} лет
📚 {profile['kurs']} курс, {profile['facultetnazvanie'] or 'Не указан'}"""
    if profile.get('osele') and profile['osele'].strip():
        text += f"\n📝 {profile['osele']}"
    return text


def get_likes_text(count: int, gender: str = None):
    if count == 0:
        return "0 человек"
    liked_word = "понравился" if gender == "Парень" else "понравилась"
    if count % 10 == 1 and count % 100 != 11:
        people_word = "человеку"
    elif 2 <= count % 10 <= 4 and (count % 100 < 10 or count % 100 >= 20):
        people_word = "человекам"
    else:
        people_word = "человек"
    return f"{liked_word} {count} {people_word}"


def make_clickable_link(telegram_id, name):
    return f'<a href="tg://user?id={telegram_id}">{name}</a>'


@router.message(F.text == "👥 Смотреть анкеты")
async def start_search(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    if not user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    profile = await db.get_profile(user["id"])
    if not profile or not profile["antetazapolnena"]:
        await message.answer("❌ Сначала заполните анкету: /start")
        return
    await show_next_profile(message.chat.id, user["id"], state)


async def show_next_profile(chat_id: int, user_id: int, state: FSMContext):
    profile = await db.get_random_profile(user_id)
    if not profile:
        await state.clear()
        await bot.send_message(
            chat_id,
            "😔 Анкеты закончились!\nНажмите '🔄 Сбросить просмотры', чтобы начать заново.",
            reply_markup=main_menu_keyboard()
        )
        return
    target_id = profile["polzovatelid"]
    user_current_target[user_id] = target_id
    await state.update_data(current_target=target_id)
    await state.set_state(SearchState.viewing)
    text = format_profile_text(profile)
    await db.add_skip(user_id, target_id)
    if profile['ssilkanafoto']:
        await bot.send_photo(chat_id=chat_id, photo=profile['ssilkanafoto'], caption=text, parse_mode="HTML", reply_markup=search_keyboard())
    else:
        await bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML", reply_markup=search_keyboard())


@router.message(SearchState.viewing, F.text == "❤️")
async def handle_like(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    from_user = await db.get_user_by_tg(tg_id)
    if not from_user:
        await message.answer("❌ Вы не зарегистрированы. Используйте /start")
        return
    from_user_id = from_user["id"]
    to_user_id = user_current_target.get(tg_id)
    if not to_user_id:
        data = await state.get_data()
        to_user_id = data.get("current_target")
        if not to_user_id:
            await message.answer("❌ Анкета не найдена. Нажмите '👥 Смотреть анкеты' для нового поиска.")
            return
    from_profile = await db.get_profile(from_user_id)
    to_user = await db.get_user_by_id(to_user_id)
    to_profile = await db.get_profile(to_user_id)
    has_mutual = await db.check_mutual_like(to_user_id, from_user_id)
    await db.add_like(from_user_id, to_user_id)
    if has_mutual:
        await db.create_chat(from_user_id, to_user_id)
        target_gender = await db.get_user_gender(to_user_id)
        target_text = get_likes_text(1, target_gender) if target_gender else "понравился 1 человеку"
        target_photo = to_profile['ssilkanafoto']
        target_anketa = f"❤️ <b>Ты {target_text}!</b>\n\n{format_profile_text(to_profile)}"
        if target_photo:
            await bot.send_photo(chat_id=message.chat.id, photo=target_photo, caption=target_anketa, parse_mode="HTML")
        else:
            await bot.send_message(chat_id=message.chat.id, text=target_anketa, parse_mode="HTML")
        target_link = make_clickable_link(to_user["telegramid"], to_profile["imya"])
        await bot.send_message(
            chat_id=message.chat.id,
            text=f"🥳 <b>Взаимная симпатия!</b>\nЧат с {target_link} открыт!",
            parse_mode="HTML", reply_markup=main_menu_keyboard(), disable_web_page_preview=True
        )
        if to_user and to_user.get("telegramid"):
            try:
                from_gender = await db.get_user_gender(from_user_id)
                from_text = get_likes_text(1, from_gender) if from_gender else "понравился 1 человеку"
                from_photo = from_profile['ssilkanafoto']
                from_anketa = f"❤️ <b>Ты {from_text}!</b>\n\n{format_profile_text(from_profile)}"
                if from_photo:
                    await bot.send_photo(chat_id=int(to_user["telegramid"]), photo=from_photo, caption=from_anketa, parse_mode="HTML")
                else:
                    await bot.send_message(chat_id=int(to_user["telegramid"]), text=from_anketa, parse_mode="HTML")
                from_link = make_clickable_link(tg_id, from_profile["imya"])
                await bot.send_message(
                    chat_id=int(to_user["telegramid"]),
                    text=f"🥳 <b>Взаимная симпатия!</b>\nЧат с {from_link} открыт!",
                    parse_mode="HTML", reply_markup=main_menu_keyboard(), disable_web_page_preview=True
                )
            except Exception as e:
                print(f"Не удалось отправить уведомление: {e}")
    else:
        if to_user and to_user.get("telegramid"):
            try:
                if to_user_id not in pending_likes:
                    pending_likes[to_user_id] = []
                pending_likes[to_user_id].append({"from_user_id": from_user_id, "from_name": from_profile['imya'], "from_photo": from_profile['ssilkanafoto']})
                user_gender = await db.get_user_gender(to_user_id)
                likes_count = len(pending_likes[to_user_id])
                likes_text = get_likes_text(likes_count, user_gender)
                await bot.send_message(
                    chat_id=int(to_user["telegramid"]),
                    text=f"🔔 <b>У тебя новый лайк!</b>\n\n❤️ Ты {likes_text}.\n\nХочешь посмотреть, кто именно?",
                    reply_markup=like_reply_keyboard(), parse_mode="HTML"
                )
            except Exception as e:
                print(f"Не удалось отправить уведомление: {e}")
    await show_next_profile(message.chat.id, from_user_id, state)


@router.message(SearchState.viewing, F.text == "👎")
async def handle_dislike(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    from_user = await db.get_user_by_tg(tg_id)
    if not from_user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    from_user_id = from_user["id"]
    to_user_id = user_current_target.get(tg_id)
    if not to_user_id:
        data = await state.get_data()
        to_user_id = data.get("current_target")
        if not to_user_id:
            await message.answer("❌ Анкета не найдена. Нажмите '👥 Смотреть анкеты' для нового поиска.")
            return
    await db.add_dislike(from_user_id, to_user_id)
    await show_next_profile(message.chat.id, from_user_id, state)


@router.message(F.text == "👀")  # показать лайк
async def show_pending_like(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    if not user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    pending = pending_likes.get(user["id"], [])
    if not pending:
        await message.answer("❌ У вас нет новых лайков.", reply_markup=main_menu_keyboard())
        return
    like_data = pending.pop(0)
    pending_likes[user["id"]] = pending
    target_user_id = like_data["from_user_id"]
    user_current_target[tg_id] = target_user_id
    await state.update_data(current_target=target_user_id, pending_like=True)
    await state.set_state(SearchState.viewing_like)
    from_profile = await db.get_profile(target_user_id)
    remaining = len(pending)
    user_gender = await db.get_user_gender(user["id"])
    likes_left_text = get_likes_text(remaining, user_gender) if remaining > 0 else "никто больше"
    text = f"❤️ <b>Кому-то понравилась твоя анкета!</b>\n\n"
    if remaining > 0:
        text += f"Ещё {likes_left_text} в очереди.\n\n"
    text += format_profile_text(from_profile)
    message_text = None
    if user["id"] in pending_messages:
        messages_list = pending_messages[user["id"]].copy()
        for i, msg in enumerate(messages_list):
            if msg["from_user_id"] == target_user_id:
                message_text = msg["message_text"]
                pending_messages[user["id"]].pop(i)
                break
    if message_text:
        text += f"\n\n💬 <b>Сообщение:</b>\n{message_text}"
    if from_profile['ssilkanafoto']:
        await bot.send_photo(chat_id=message.chat.id, photo=from_profile['ssilkanafoto'], caption=text, parse_mode="HTML", reply_markup=respond_keyboard())
    else:
        await bot.send_message(chat_id=message.chat.id, text=text, parse_mode="HTML", reply_markup=respond_keyboard())


@router.message(F.text == "👎")  # пропустить лайк
async def skip_pending_like(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    if user and user["id"] in pending_likes and pending_likes[user["id"]]:
        await show_pending_like(message, state)
    else:
        await state.clear()
        await message.answer("🏠 <b>Главное меню</b>", parse_mode="HTML", reply_markup=main_menu_keyboard())


@router.message(SearchState.viewing, F.text == "💌")
async def ask_message(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    to_user_id = user_current_target.get(tg_id)
    if not to_user_id:
        data = await state.get_data()
        to_user_id = data.get("current_target")
    if not to_user_id:
        await message.answer("❌ Ошибка, начните поиск заново.")
        return
    await state.update_data(message_target=to_user_id)
    await message.answer("✏️ <b>Введите текст сообщения</b> (или /cancel):", parse_mode="HTML")
    await state.set_state(SearchState.messaging)


@router.message(SearchState.messaging)
async def send_message_with_like(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отправка отменена.", reply_markup=main_menu_keyboard())
        return
    tg_id = message.from_user.id
    from_user = await db.get_user_by_tg(tg_id)
    if not from_user:
        await message.answer("❌ Сначала зарегистрируйтесь: /start")
        return
    from_user_id = from_user["id"]
    data = await state.get_data()
    to_user_id = data.get("message_target")
    if not to_user_id:
        await message.answer("❌ Ошибка, попробуйте снова.")
        await state.clear()
        return
    from_profile = await db.get_profile(from_user_id)
    to_user = await db.get_user_by_id(to_user_id)
    await db.add_like(from_user_id, to_user_id)
    if to_user_id not in pending_messages:
        pending_messages[to_user_id] = []
    pending_messages[to_user_id].append({"from_user_id": from_user_id, "from_name": from_profile['imya'], "from_photo": from_profile['ssilkanafoto'], "message_text": message.text})
    if to_user_id not in pending_likes:
        pending_likes[to_user_id] = []
    pending_likes[to_user_id].append({"from_user_id": from_user_id, "from_name": from_profile['imya'], "from_photo": from_profile['ssilkanafoto']})
    if to_user and to_user.get("telegramid"):
        try:
            user_gender = await db.get_user_gender(to_user_id)
            likes_count = len(pending_likes[to_user_id])
            likes_text = get_likes_text(likes_count, user_gender)
            await bot.send_message(
                chat_id=int(to_user["telegramid"]),
                text=f"🔔 <b>У тебя новый лайк!</b>\n\n❤️ Ты {likes_text}.\n\nХочешь посмотреть, кто именно?",
                reply_markup=like_reply_keyboard(), parse_mode="HTML"
            )
        except Exception as e:
            print(f"Не удалось отправить уведомление: {e}")
    await show_next_profile(message.chat.id, from_user_id, state)


@router.message(SearchState.messaging, F.text == "/cancel")
async def cancel_message_input(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Отправка отменена.", reply_markup=main_menu_keyboard())


@router.message(SearchState.viewing_like, F.text == "❤️")
async def respond_with_like(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    from_user = await db.get_user_by_tg(tg_id)
    if not from_user:
        await message.answer("❌ Вы не зарегистрированы. Используйте /start")
        return
    from_user_id = from_user["id"]
    data = await state.get_data()
    to_user_id = data.get("current_target")
    if not to_user_id:
        await message.answer("❌ Ошибка, попробуйте снова.")
        await state.clear()
        return
    await db.add_like(from_user_id, to_user_id)
    to_user = await db.get_user_by_id(to_user_id)
    to_profile = await db.get_profile(to_user_id)
    from_profile = await db.get_profile(from_user_id)
    await db.create_chat(from_user_id, to_user_id)
    target_link = make_clickable_link(to_user["telegramid"], to_profile["imya"])
    await bot.send_message(
        chat_id=message.chat.id,
        text=f"🥳 <b>Отлично!</b> Начинай общаться с {target_link}!",
        parse_mode="HTML", reply_markup=main_menu_keyboard(), disable_web_page_preview=True
    )
    if to_user and to_user.get("telegramid"):
        try:
            from_gender = await db.get_user_gender(from_user_id)
            from_text = get_likes_text(1, from_gender) if from_gender else "понравился 1 человеку"
            from_photo = from_profile['ssilkanafoto']
            from_anketa = f"❤️ <b>Ты {from_text}!</b>\n\n{format_profile_text(from_profile)}"
            if from_photo:
                await bot.send_photo(chat_id=int(to_user["telegramid"]), photo=from_photo, caption=from_anketa, parse_mode="HTML")
            else:
                await bot.send_message(chat_id=int(to_user["telegramid"]), text=from_anketa, parse_mode="HTML")
            from_link = make_clickable_link(tg_id, from_profile["imya"])
            await bot.send_message(
                chat_id=int(to_user["telegramid"]),
                text=f"🥳 <b>Взаимная симпатия!</b>\nЧат с {from_link} открыт!",
                parse_mode="HTML", reply_markup=main_menu_keyboard(), disable_web_page_preview=True
            )
        except Exception as e:
            print(f"Не удалось отправить уведомление: {e}")
    if from_user_id in pending_likes and pending_likes[from_user_id]:
        await show_pending_like(message, state)
    else:
        await state.clear()
        await message.answer("🏠 <b>Главное меню</b>", parse_mode="HTML", reply_markup=main_menu_keyboard())


@router.message(SearchState.viewing_like, F.text == "👎")
async def reject_like(message: Message, state: FSMContext):
    tg_id = message.from_user.id
    user = await db.get_user_by_tg(tg_id)
    from_user_id = user["id"] if user else None
    await state.clear()
    if from_user_id and from_user_id in pending_likes and pending_likes[from_user_id]:
        await show_pending_like(message, state)
    else:
        await message.answer("🏠 <b>Главное меню</b>", parse_mode="HTML", reply_markup=main_menu_keyboard())


@router.message(SearchState.viewing, F.text == "⏸")
async def handle_pause(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("⏸ <b>Пауза</b>\nНажмите '👥 Смотреть анкеты' для продолжения.", parse_mode="HTML", reply_markup=main_menu_keyboard())


@router.message(SearchState.viewing, F.text == "🏠")
async def back_to_menu(message: Message, state: FSMContext):
    await state.clear()
    tg_id = message.from_user.id
    if tg_id in user_current_target:
        del user_current_target[tg_id]
    await message.answer("🏠 <b>Главное меню</b>", parse_mode="HTML", reply_markup=main_menu_keyboard())


@router.message()
async def handle_unknown_message(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("🏠 <b>Главное меню</b>", parse_mode="HTML", reply_markup=main_menu_keyboard())