from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def user_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Личный кабинет")],
            [KeyboardButton(text="Объявление"), KeyboardButton(text="Пополнить баланс")],
        ],
        resize_keyboard=True
    )

def moderator_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Модерация")],
            [KeyboardButton(text="Начислить баланс")],
        ],
        resize_keyboard=True
    )

def ad_moderation_kb(ad_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Разместить", callback_data=f"ad:approve:{ad_id}"),
            InlineKeyboardButton(text="❌ Не размещать", callback_data=f"ad:reject:{ad_id}")
        ]
    ])

def back_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⬅️ Назад")]],
        resize_keyboard=True
    )


def moderator_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Модерация")],
            [KeyboardButton(text="Начислить баланс")],
            [KeyboardButton(text="Изменить контакты пользователя")],
        ],
        resize_keyboard=True
    )
