from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def user_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Личный кабинет")],
            [KeyboardButton(text="Объявление"), KeyboardButton(text="Пополнить баланс")],
        ],
        resize_keyboard=True
    )

# def moderator_menu():
#     return ReplyKeyboardMarkup(
#         keyboard=[
#             [KeyboardButton(text="Модерация")],
#             [KeyboardButton(text="Начислить баланс")],
            
#         ],
#         resize_keyboard=True
#     )

def ad_moderation_kb(ad_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Разместить", callback_data=f"ad:approve:{ad_id}"),
            InlineKeyboardButton(text="❌ Не размещать", callback_data=f"ad:reject:{ad_id}")
        ]
    ])
    
def ad_public_kb(target_tg_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Отзывы автора", callback_data=f"reviews:view:{target_tg_id}")]
    ])

def back_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⬅️ Назад")]],
        resize_keyboard=True
    )
    
def reviews_menu_kb(target_tg_id: int):
    
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👍 Добавить отзыв", callback_data=f"reviews:add:1:{target_tg_id}"),
            InlineKeyboardButton(text="👎 Добавить отзыв", callback_data=f"reviews:add:0:{target_tg_id}")
        ],
        [InlineKeyboardButton(text="❌ Закрыть", callback_data="delete_msg")]
    ])


def moderator_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Модерация")],
            [KeyboardButton(text="Начислить баланс"), KeyboardButton(text="Изменить контакты")],
            [KeyboardButton(text="Удалить пользователя")],
        ],
        resize_keyboard=True
    )
    
def confirm_delete_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да, удалить"), KeyboardButton(text="Отмена")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )