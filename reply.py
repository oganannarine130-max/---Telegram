from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def main_menu_keyboard():
    """Главное меню (всегда видно)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Моя анкета")],
            [KeyboardButton(text="👥 Смотреть анкеты")],
            [KeyboardButton(text="✏️ Редактировать анкету")],
            [KeyboardButton(text="🔴 Отключить анкету")],
            [KeyboardButton(text="🔄 Сбросить просмотры")]
        ],
        resize_keyboard=True
    )


def search_keyboard():
    """Клавиатура для просмотра анкет - только смайлики"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❤️"), KeyboardButton(text="💌")],
            [KeyboardButton(text="👎"), KeyboardButton(text="⏸")],
            [KeyboardButton(text="🏠")]
        ],
        resize_keyboard=True
    )


def gender_keyboard():
    """Inline-клавиатура для выбора пола"""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Парень", callback_data="gender_male")],
            [InlineKeyboardButton(text="Девушка", callback_data="gender_female")]
        ]
    )


def looking_for_keyboard():
    """Inline-клавиатура для выбора кого ищет пользователь"""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Парней", callback_data="looking_male")],
            [InlineKeyboardButton(text="Девушек", callback_data="looking_female")],
            [InlineKeyboardButton(text="Всех", callback_data="looking_all")]
        ]
    )


def faculty_keyboard():
    """Inline-клавиатура для выбора факультета"""
    faculties = [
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
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for i, faculty_name in enumerate(faculties):
        kb.inline_keyboard.append([InlineKeyboardButton(text=faculty_name, callback_data=f"fac_{i}")])
    return kb


def back_to_menu_keyboard():
    """Клавиатура с кнопкой возврата в главное меню"""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🏠")]],
        resize_keyboard=True
    )