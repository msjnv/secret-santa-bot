
import secrets

from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from sqlalchemy import select, func, delete

from secret_santa.database.db import SessionFactory
from secret_santa.database.models import (
    Game,
    Participant,
    Assignment,
)


router = Router()


async def get_owned_game(session, game_id: int, user_id: int):
    result = await session.execute(
        select(Game).where(
            Game.id == game_id,
            Game.owner_id == user_id,
        )
    )
    return result.scalar_one_or_none()


def settings_keyboard(game):
    game_id = game.id

    join_text = (
        "🔓 Qabulni ochish"
        if game.is_closed
        else "🔒 Qabulni yopish"
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="👥 Minimal ishtirokchilar soni",
                    callback_data=f"min_menu:{game_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=join_text,
                    callback_data=f"toggle_join:{game_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📊 O‘yin statistikasi",
                    callback_data=f"stats:{game_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔗 Taklif havolasini yangilash",
                    callback_data=f"regen_invite:{game_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗑 O‘yinni o‘chirish",
                    callback_data=f"delete_game:{game_id}",
                )
            ],
        ]
    )


async def show_settings(callback: CallbackQuery, game_id: int):
    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        if game.status != "waiting":
            await callback.answer(
                "Boshlangan o‘yinni sozlab bo‘lmaydi.",
                show_alert=True,
            )
            return

        title = game.title
        min_count = game.min_participants
        closed = game.is_closed
        keyboard = settings_keyboard(game)

    status = "🔒 Yopiq" if closed else "🟢 Ochiq"

    await callback.message.edit_text(
        f"⚙️ <b>{title}</b>\n\n"
        f"👥 Minimal ishtirokchilar: {min_count}\n"
        f"📌 Qabul holati: {status}\n\n"
        "Kerakli sozlamani tanlang:",
        reply_markup=keyboard,
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("settings:"))
async def open_settings(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])
    await show_settings(callback, game_id)
    await callback.answer()


# ==========================================
# MINIMAL ISHTIROKCHILAR SONI
# ==========================================

@router.callback_query(F.data.startswith("min_menu:"))
async def min_menu(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "Bu sozlamani o‘zgartirib bo‘lmaydi.",
                show_alert=True,
            )
            return

        current_min = game.min_participants

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{'✅ ' if current_min == 3 else ''}3 nafar",
                    callback_data=f"set_min:{game_id}:3",
                ),
                InlineKeyboardButton(
                    text=f"{'✅ ' if current_min == 5 else ''}5 nafar",
                    callback_data=f"set_min:{game_id}:5",
                ),
                InlineKeyboardButton(
                    text=f"{'✅ ' if current_min == 10 else ''}10 nafar",
                    callback_data=f"set_min:{game_id}:10",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Sozlamalarga qaytish",
                    callback_data=f"settings:{game_id}",
                )
            ],
        ]
    )

    await callback.message.edit_text(
        f"👥 Minimal ishtirokchilar soni\n\n"
        f"Hozirgi qiymat: {current_min}\n\n"
        "Yangi minimal sonni tanlang:",
        reply_markup=keyboard,
    )

    await callback.answer()


@router.callback_query(F.data.startswith("set_min:"))
async def set_minimum(callback: CallbackQuery):
    _, game_id, value = callback.data.split(":")
    game_id = int(game_id)
    value = int(value)

    if value not in (3, 5, 10):
        await callback.answer("Noto‘g‘ri qiymat.")
        return

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "Bu o‘yinni o‘zgartirib bo‘lmaydi.",
                show_alert=True,
            )
            return

        game.min_participants = value
        await session.commit()

    await callback.answer(
        f"Minimal son {value} ga o‘zgartirildi!"
    )

    await show_settings(callback, game_id)


# ==========================================
# ISHTIROKCHILAR QABULINI OCHISH / YOPISH
# ==========================================

@router.callback_query(F.data.startswith("toggle_join:"))
async def toggle_join(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "Bu o‘yinni o‘zgartirib bo‘lmaydi.",
                show_alert=True,
            )
            return

        game.is_closed = not game.is_closed
        closed = game.is_closed

        await session.commit()

    await callback.answer(
        "Qabul yopildi." if closed else "Qabul qayta ochildi."
    )

    await show_settings(callback, game_id)


# ==========================================
# O‘YIN STATISTIKASI
# ==========================================

@router.callback_query(F.data.startswith("stats:"))
async def game_stats(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        participants_result = await session.execute(
            select(func.count(Participant.id)).where(
                Participant.game_id == game_id
            )
        )

        wishlist_result = await session.execute(
            select(func.count(Participant.id)).where(
                Participant.game_id == game_id,
                Participant.wishlist.is_not(None),
                Participant.wishlist != "",
            )
        )

        participants_count = participants_result.scalar_one()
        wishlist_count = wishlist_result.scalar_one()

        title = game.title
        minimum = game.min_participants

    await callback.message.edit_text(
        f"📊 <b>{title} — statistika</b>\n\n"
        f"👥 Ishtirokchilar: {participants_count}\n"
        f"📝 Istak yozganlar: {wishlist_count}\n"
        f"⏳ Istak yozmaganlar: "
        f"{participants_count - wishlist_count}\n"
        f"🎯 Minimal talab: {minimum}\n",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="⬅️ Sozlamalarga qaytish",
                        callback_data=f"settings:{game_id}",
                    )
                ]
            ]
        ),
        parse_mode="HTML",
    )

    await callback.answer()


# ==========================================
# TAKLIF HAVOLASINI YANGILASH
# ==========================================

@router.callback_query(F.data.startswith("regen_invite:"))
async def regenerate_invite(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "Havolani yangilab bo‘lmaydi.",
                show_alert=True,
            )
            return

        game.invite_code = secrets.token_urlsafe(16)
        await session.commit()

        new_code = game.invite_code
        title = game.title

    bot_info = await callback.bot.get_me()

    invite_link = (
        f"https://t.me/{bot_info.username}"
        f"?start=join_{new_code}"
    )

    await callback.message.edit_text(
        f"✅ <b>Taklif havolasi yangilandi!</b>\n\n"
        f"🎁 O‘yin: {title}\n\n"
        f"🔗 Yangi havola:\n{invite_link}\n\n"
        "⚠️ Eski havola endi ishlamaydi.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="⬅️ Sozlamalarga qaytish",
                        callback_data=f"settings:{game_id}",
                    )
                ]
            ]
        ),
        parse_mode="HTML",
    )

    await callback.answer("Havola yangilandi!")


# ==========================================
# O‘YINNI O‘CHIRISH
# ==========================================

@router.callback_query(F.data.startswith("delete_game:"))
async def delete_game_confirm(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "Faqat boshlanmagan o‘yinni o‘chirish mumkin.",
                show_alert=True,
            )
            return

        title = game.title

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🗑 Ha, o‘chirilsin",
                    callback_data=f"confirm_delete:{game_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data=f"settings:{game_id}",
                )
            ],
        ]
    )

    await callback.message.edit_text(
        f"⚠️ <b>O‘yinni o‘chirish</b>\n\n"
        f"«{title}» o‘yinini o‘chirmoqchimisiz?\n\n"
        "O‘yin, uning ishtirokchilari va tegishli "
        "ma’lumotlari bazadan o‘chiriladi.\n"
        "Bu amalni ortga qaytarib bo‘lmaydi.",
        reply_markup=keyboard,
        parse_mode="HTML",
    )

    await callback.answer()


@router.callback_query(F.data.startswith("confirm_delete:"))
async def delete_game_execute(callback: CallbackQuery):
    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:
        game = await get_owned_game(
            session,
            game_id,
            callback.from_user.id,
        )

        if game is None or game.status != "waiting":
            await callback.answer(
                "O‘yinni o‘chirish mumkin emas.",
                show_alert=True,
            )
            return

        # Bog‘liq ma'lumotlarni ham qo‘lda o‘chiramiz
        await session.execute(
            delete(Assignment).where(
                Assignment.game_id == game_id
            )
        )

        await session.execute(
            delete(Participant).where(
                Participant.game_id == game_id
            )
        )

        await session.delete(game)
        await session.commit()

    await callback.message.edit_text(
        "✅ O‘yin va unga tegishli ma’lumotlar o‘chirildi."
    )

    await callback.answer("O‘yin o‘chirildi!")
