import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

import db
from config import BOT_TOKEN, MODERATOR_IDS, AD_PRICE
from keyboards import user_menu, moderator_menu, ad_moderation_kb, back_kb, confirm_delete_kb, reviews_menu_kb, ad_public_kb
from states import Profile, AdCreate, Promo, Reject, ModBalance
from states import ModContacts, ModDeleteUser, LeaveReview  # не забудь импорт

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

async def get_balance_and_contacts(tg_id: int):
    user = await db.get_user_by_tg(tg_id)
    if not user:
        return 0, None
    balance = user[5]
    contacts = user[3]
    return balance, contacts

def is_moderator(tg_id: int) -> bool:
    return tg_id in MODERATOR_IDS

async def ensure_roles(tg_id: int):
    await db.create_user_if_needed(tg_id)
    if is_moderator(tg_id):
        await db.set_role(tg_id, "moderator")

@dp.message(CommandStart())
async def start(message: Message):
    await ensure_roles(message.from_user.id)
    user = await db.get_user_by_tg(message.from_user.id)

    is_mod = bool(user and user[2] == "moderator")
    kb = moderator_menu() if is_mod else user_menu()

    await message.answer(
        "Привет! Это лента объявлений.\n\n"
        "Чтобы подать объявление — заполни контакты в «Личный кабинет».",
        reply_markup=kb
    )

@dp.message(F.text == "Личный кабинет")
async def cabinet(message: Message, state: FSMContext):
    user = await db.get_user_by_tg(message.from_user.id)
    contacts = user[3] if user else None
    bal = user[5] if user else 0

    # если контакты уже есть — запрещаем редактирование
    if contacts and contacts.strip():
        await state.clear()
        await message.answer(
            f"Ваш баланс: {bal}\n"
            f"Контакты: {contacts}\n\n"
            "Контакты уже сохранены и не могут быть изменены.\n"
            "Если нужно поменять — напишите модератору.",
            reply_markup=user_menu()
        )
        return

    # контактов нет — разрешаем заполнить 1 раз
    await message.answer(
        f"Ваш баланс: {bal}\n"
        f"Контакты: не заполнены\n\n"
        "Отправьте одним сообщением ваши контакты (телефон/username/ссылку)\n"
        "или нажмите «Назад».",
        reply_markup=back_kb()
    )
    await state.set_state(Profile.contacts)

@dp.message(Profile.contacts)
async def save_contacts(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text == "⬅️ Назад":
        await state.clear()
        await message.answer("Вы вернулись в меню.", reply_markup=user_menu())
        return

    if text in {"Объявление", "Пополнить баланс", "Личный кабинет", "Модерация"}:
        await message.answer("Пожалуйста, введите контакты текстом (например: @username или номер) или нажмите «Назад».")
        return

    if len(text) < 3:
        await message.answer("Контакты слишком короткие. Попробуйте еще раз.")
        return

    await db.create_user_if_needed(message.from_user.id)
    await db.update_contacts(message.from_user.id, text)
    
    await state.clear()
    await message.answer(f"Контакты сохранены: {text} ✅", reply_markup=user_menu())

@dp.message(F.text == "Изменить контакты пользователя")
async def mod_contacts_start(message: Message, state: FSMContext):
    await ensure_roles(message.from_user.id)
    user = await db.get_user_by_tg(message.from_user.id)
    if not user or user[2] != "moderator":
        await message.answer("Нет доступа.")
        return

    await message.answer("Введи TG ID пользователя (числом):")
    await state.set_state(ModContacts.tg_id)

@dp.message(ModContacts.tg_id)
async def mod_contacts_tg(message: Message, state: FSMContext):
    try:
        tg_id = int((message.text or "").strip())
    except:
        await message.answer("Нужно число (TG ID). Попробуй ещё раз.")
        return

    await db.create_user_if_needed(tg_id)
    await state.update_data(target_tg=tg_id)
    await message.answer("Введи новые контакты пользователя одним сообщением:")
    await state.set_state(ModContacts.contacts)

@dp.message(ModContacts.contacts)
async def mod_contacts_set(message: Message, state: FSMContext):
    data = await state.get_data()
    target_tg = data.get("target_tg")
    contacts = (message.text or "").strip()
    if len(contacts) < 3:
        await message.answer("Слишком коротко. Введите контакты нормально.")
        return

    await db.update_contacts(target_tg, contacts)
    await state.clear()
    await message.answer(f"Готово ✅ Контакты пользователю {target_tg} обновлены.")
    try:
        await bot.send_message(target_tg, "📌 Ваши контакты были обновлены модератором.")
    except:
        pass



@dp.message(F.text == "Пополнить баланс")
async def topup(message: Message, state: FSMContext):
    await message.answer("Введи промокод одним сообщением:")
    await state.set_state(Promo.code)

@dp.message(Promo.code)
async def promo_redeem(message: Message, state: FSMContext):
    ok, res = await db.redeem_promo(message.from_user.id, message.text)
    await state.clear()
    if not ok:
        await message.answer(f"Не получилось: {res}", reply_markup=user_menu())
        return
    await message.answer(f"Готово! Начислено: {res}", reply_markup=user_menu())

@dp.message(F.text == "Объявление")
async def ad_start(message: Message, state: FSMContext):
    bal, contacts = await get_balance_and_contacts(message.from_user.id)
    if not contacts:
        await message.answer("Сначала заполни контакты в «Личный кабинет».")
        return

    await message.answer(
        f"Ваш баланс: {bal}\n"
        f"Цена размещения: {AD_PRICE} (списывается сразу; при отказе вернем)\n\n"
        "Отправь текст объявления одним сообщением."
    )
    await state.set_state(AdCreate.text)


@dp.message(AdCreate.text)
async def ad_submit(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if len(text) < 10:
        await message.answer("Слишком коротко. Напиши подробнее.")
        return

    bal, contacts = await get_balance_and_contacts(message.from_user.id)
    if not contacts:
        await message.answer("Контакты не заполнены. Заполни в «Личный кабинет».")
        await state.clear()
        return

    ok, new_balance = await db.charge_balance(message.from_user.id, AD_PRICE, meta="submit_ad")
    if not ok:
        await message.answer(f"Недостаточно средств. Баланс: {bal}. Пополни баланс.")
        await state.clear()
        return

    ad_id = await db.create_ad(message.from_user.id, text, AD_PRICE)
    await state.clear()

    await message.answer(f"Объявление отправлено на модерацию ✅ (ID {ad_id}). Баланс: {new_balance}")

    # модератору отправляем с контактами
    mod_text = (
        f"🆕 Новое объявление на модерации (ID {ad_id})\n"
        f"Автор: {message.from_user.id}\n"
        f"Контакты: {contacts}\n\n"
        f"{text}"
    )
    for mod_id in MODERATOR_IDS:
        await bot.send_message(mod_id, mod_text, reply_markup=ad_moderation_kb(ad_id))


# ===== MODERATOR =====

@dp.message(F.text == "Модерация")
async def moderation_list(message: Message):
    await ensure_roles(message.from_user.id)
    user = await db.get_user_by_tg(message.from_user.id)
    if not user or user[2] != "moderator":
        await message.answer("Нет доступа.")
        return

    items = await db.pending_ads(limit=20)
    if not items:
        await message.answer("Очередь модерации пустая.")
        return

    await message.answer(f"В очереди: {len(items)} шт.")
    for ad_id, author_tg, text, price, created_at in items:
        await message.answer(
            f"ID {ad_id} | автор {author_tg} | цена {price}\n"
            f"Создано: {created_at}\n\n{text}",
            reply_markup=ad_moderation_kb(ad_id)
        )

@dp.callback_query(F.data.startswith("ad:approve:"))
async def approve_ad(cb: CallbackQuery):
    ...
    ad_id = int(cb.data.split(":")[-1])
    ad = await db.get_ad(ad_id)
    if not ad:
        ...
    _, author_tg, text, price, status = ad
    if status != "pending":
        ...

    # получаем контакты автора
    bal, contacts = await get_balance_and_contacts(author_tg)
    contacts_line = contacts or "не указаны"
    
    likes, dislikes = await db.get_user_rating(author_tg)
    rating_str = f"Рейтинг: 👍 {likes} | 👎 {dislikes}"

    await db.set_ad_status(ad_id, "approved")

    public_text = f"📌 Новое объявление:\n\n{text}\n\n📞 Контакты: {contacts_line}\n"f"{rating_str}"

    subs = await db.subscribed_users()
    kb = ad_public_kb(author_tg)
    delivered = 0
    for uid in subs:
        try:
            await bot.send_message(uid, public_text, reply_markup=kb)
            delivered += 1
        except:
            pass

    ...


@dp.callback_query(F.data.startswith("ad:reject:"))
async def reject_ad(cb: CallbackQuery, state: FSMContext):
    await ensure_roles(cb.from_user.id)
    user = await db.get_user_by_tg(cb.from_user.id)
    if not user or user[2] != "moderator":
        await cb.answer("Нет доступа", show_alert=True)
        return

    ad_id = int(cb.data.split(":")[-1])
    ad = await db.get_ad(ad_id)
    if not ad:
        await cb.answer("Не найдено", show_alert=True)
        return
    if ad[4] != "pending":
        await cb.answer("Уже обработано", show_alert=True)
        return

    await state.update_data(reject_ad_id=ad_id)
    await state.set_state(Reject.reason)
    await cb.answer()
    await cb.message.answer(f"Напиши причину отказа для объявления ID {ad_id} одним сообщением:")

@dp.message(Reject.reason)
async def reject_reason(message: Message, state: FSMContext):
    data = await state.get_data()
    ad_id = data.get("reject_ad_id")
    reason = (message.text or "").strip()
    await state.clear()

    ad = await db.get_ad(ad_id)
    if not ad:
        await message.answer("Объявление не найдено.")
        return

    _, author_tg, text, price, status = ad
    if status != "pending":
        await message.answer("Уже обработано.")
        return

    await db.set_ad_status(ad_id, "rejected", reason=reason)
    # возврат средств
    await db.add_balance(author_tg, price, tx_type="refund", meta=f"ad_id={ad_id}")

    await message.answer(f"❌ Отклонено. Причина записана. Деньги возвращены пользователю (+{price}).")

    try:
        await bot.send_message(author_tg, f"❌ Ваше объявление (ID {ad_id}) отклонено.\nПричина: {reason}\nСредства возвращены: +{price}")
    except:
        pass

@dp.message(F.text == "Начислить баланс")
async def mod_balance_start(message: Message, state: FSMContext):
    await ensure_roles(message.from_user.id)
    user = await db.get_user_by_tg(message.from_user.id)
    if not user or user[2] != "moderator":
        await message.answer("Нет доступа.")
        return
    await message.answer("Введи TG ID пользователя (числом):")
    await state.set_state(ModBalance.tg_id)

@dp.message(ModBalance.tg_id)
async def mod_balance_tg(message: Message, state: FSMContext):
    try:
        tg_id = int((message.text or "").strip())
    except:
        await message.answer("Нужно число (TG ID). Попробуй еще раз.")
        return
    await state.update_data(target_tg=tg_id)
    await message.answer("Сколько начислить? (целое число)")
    await state.set_state(ModBalance.amount)

@dp.message(ModBalance.amount)
async def mod_balance_amount(message: Message, state: FSMContext):
    data = await state.get_data()
    target_tg = data.get("target_tg")
    try:
        amount = int((message.text or "").strip())
    except:
        await message.answer("Нужно целое число.")
        return
    await state.clear()
    await db.create_user_if_needed(target_tg)
    await db.add_balance(target_tg, amount, tx_type="admin_topup", meta=f"by={message.from_user.id}")
    await message.answer(f"Готово ✅ Начислено пользователю {target_tg}: {amount}")

@dp.message(F.text == "Удалить пользователя")
async def delete_user_start(message: Message, state: FSMContext):
    await ensure_roles(message.from_user.id)
    if not is_moderator(message.from_user.id):
        return
    
    await message.answer("Введи TG ID пользователя для удаления (число):", reply_markup=back_kb())
    await state.set_state(ModDeleteUser.tg_id)

@dp.message(ModDeleteUser.tg_id)
async def delete_user_ask_confirm(message: Message, state: FSMContext):
    if message.text == "⬅️ Назад":
        await state.clear()
        await message.answer("Отмена", reply_markup=moderator_menu())
        return

    try:
        tg_id = int(message.text.strip())
    except:
        await message.answer("Нужно число.")
        return

    user = await db.get_user_by_tg(tg_id)
    if not user:
        await message.answer("Пользователь не найден в базе.")
        return

    await state.update_data(del_tg_id=tg_id)
    await message.answer(
        f"Вы уверены, что хотите удалить пользователя {tg_id}?\n"
        "Будут удалены его баланс, объявления и отзывы.",
        reply_markup=confirm_delete_kb()
    )
    await state.set_state(ModDeleteUser.confirm)

@dp.message(ModDeleteUser.confirm)
async def delete_user_confirm(message: Message, state: FSMContext):
    if message.text == "Да, удалить":
        data = await state.get_data()
        target_id = data.get("del_tg_id")
        await db.delete_user(target_id)
        await message.answer(f"Пользователь {target_id} удален.", reply_markup=moderator_menu())
    else:
        await message.answer("Удаление отменено.", reply_markup=moderator_menu())
    
    await state.clear()
    
@dp.callback_query(F.data.startswith("reviews:view:"))
async def view_reviews(cb: CallbackQuery):
    target_tg = int(cb.data.split(":")[-1])
    
    likes, dislikes = await db.get_user_rating(target_tg)
    reviews = await db.get_reviews_list(target_tg)
    
    text_head = f"📊 Рейтинг пользователя {target_tg}:\n👍 {likes}  |  👎 {dislikes}\n\nПоследние отзывы:\n"
    
    if not reviews:
        text_body = "Отзывов пока нет."
    else:
        lines = []
        for is_pos, comm, date in reviews:
            icon = "👍" if is_pos else "👎"
            c_text = f": {comm}" if comm else ""
            lines.append(f"{icon} {date[:10]}{c_text}")
        text_body = "\n".join(lines)
        
    await cb.message.answer(
        text_head + text_body,
        reply_markup=reviews_menu_kb(target_tg)
    )
    await cb.answer()

@dp.callback_query(F.data == "delete_msg")
async def delete_msg_handler(cb: CallbackQuery):
    await cb.message.delete()

@dp.callback_query(F.data.startswith("reviews:add:"))
async def add_review_start(cb: CallbackQuery, state: FSMContext):
    parts = cb.data.split(":")
    is_pos = bool(int(parts[2]))
    target_tg = int(parts[3])

    if cb.from_user.id == target_tg:
        await cb.answer("Нельзя оценивать самого себя!", show_alert=True)
        return

    await state.update_data(review_target=target_tg, review_pos=is_pos)
    
    type_text = "положительный" if is_pos else "отрицательный"
    await cb.message.answer(
        f"Напишите комментарий к {type_text} отзыву (одним сообщением):",
        reply_markup=back_kb() # Чтобы можно было отменить
    )
    await state.set_state(LeaveReview.comment)
    await cb.answer()

@dp.message(LeaveReview.comment)
async def add_review_finish(message: Message, state: FSMContext):
    if message.text == "⬅️ Назад":
        await state.clear()
        await message.answer("Отмена создания отзыва.", reply_markup=user_menu())
        return

    data = await state.get_data()
    target_tg = data.get("review_target")
    is_pos = data.get("review_pos")
    comment = (message.text or "").strip()
    
    if len(comment) > 200:
        await message.answer("Комментарий слишком длинный (макс 200 симв). Сократите.")
        return

    success, res_msg = await db.add_review(message.from_user.id, target_tg, is_pos, comment)
    
    await state.clear()
    
    if success:
        await message.answer(f"Отзыв записан! {res_msg}", reply_markup=user_menu())
        try:
            icon = "👍" if is_pos else "👎"
            await bot.send_message(target_tg, f"Вам оставили новый отзыв: {icon}\n\"{comment}\"")
        except:
            pass
    else:
        await message.answer(f"Ошибка: {res_msg}", reply_markup=user_menu())

async def main():
    await db.init_db()
    # можно заранее добавить тестовый промокод через прямой SQL или отдельную админ-команду
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
