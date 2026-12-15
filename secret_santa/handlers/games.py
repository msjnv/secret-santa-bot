
import secrets
import random

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from sqlalchemy import select, func

from secret_santa.database.db import SessionFactory
from secret_santa.database.models import (
    Game,
    Participant,
    Assignment,
)
from secret_santa.keyboards.main_menu import get_main_menu


router = Router()

GAMES_PER_PAGE = 8
CANCEL_TEXT = "❌ Bekor qilish"


class CreateGame(StatesGroup):
    waiting_for_title = State()


class WishlistState(StatesGroup):
    waiting_for_text = State()


# ==========================================
# YANGI O'YIN YARATISH
# ==========================================

@router.message(F.text == "🎅 Yangi o‘yin")
async def create_game_start(message: Message, state: FSMContext):

    await state.clear()
    await state.set_state(CreateGame.waiting_for_title)

    await message.answer(
        "🎅 Yangi o‘yin yaratamiz!\n\n"
        "O‘yin nomini kiriting.\n"
        "Masalan: Yangi yil 2027"
    )


@router.message(CreateGame.waiting_for_title)
async def create_game_finish(message: Message, state: FSMContext):

    title = (message.text or "").strip()

    if not title or len(title) > 100:
        await message.answer(
            "O‘yin nomi 1–100 ta belgidan iborat bo‘lishi kerak."
        )
        return

    invite_code = secrets.token_urlsafe(8)

    async with SessionFactory() as session:

        game = Game(
            owner_id=message.from_user.id,
            title=title,
            invite_code=invite_code,
        )

        session.add(game)
        await session.commit()
        await session.refresh(game)

        game_id = game.id

    bot_info = await message.bot.get_me()

    invite_link = (
        f"https://t.me/{bot_info.username}"
        f"?start=join_{invite_code}"
    )

    await state.clear()

    await message.answer(
        f"🎉 O‘yin yaratildi!\n\n"
        f"🎅 Nomi: {title}\n"
        f"🆔 ID: {game_id}\n\n"
        f"🔗 Taklif havolasi:\n{invite_link}",
        reply_markup=get_main_menu(message.from_user.id),
    )


# ==========================================
# MENING O'YINLARIM
# ==========================================

async def show_games_page(
    message,
    user_id: int,
    page: int = 0,
    edit: bool = False,
):

    async with SessionFactory() as session:

        total_result = await session.execute(
            select(func.count(Game.id)).where(
                Game.owner_id == user_id
            )
        )

        total = total_result.scalar_one()

        if total == 0:
            if edit:
                await message.edit_text(
                    "Siz hali o‘yin yaratmagansiz."
                )
            else:
                await message.answer(
                    "Siz hali o‘yin yaratmagansiz."
                )
            return

        total_pages = (total + GAMES_PER_PAGE - 1) // GAMES_PER_PAGE
        page = max(0, min(page, total_pages - 1))

        result = await session.execute(
            select(Game)
            .where(Game.owner_id == user_id)
            .order_by(Game.id.desc())
            .offset(page * GAMES_PER_PAGE)
            .limit(GAMES_PER_PAGE)
        )

        games = result.scalars().all()

    keyboard = []

    for game in games:
        keyboard.append([
            InlineKeyboardButton(
                text=f"🎁 {game.title}",
                callback_data=f"game:{game.id}:{page}",
            )
        ])

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                text="⬅️ Oldingi",
                callback_data=f"games_page:{page - 1}",
            )
        )

    if page < total_pages - 1:
        navigation.append(
            InlineKeyboardButton(
                text="Keyingi ➡️",
                callback_data=f"games_page:{page + 1}",
            )
        )

    if navigation:
        keyboard.append(navigation)

    text = (
        "🎅 **Mening o‘yinlarim**\n\n"
        "Kerakli o‘yinni tanlang.\n\n"
        f"📁 Jami o‘yinlar: {total}\n"
        f"📄 Sahifa: {page + 1}/{total_pages}"
    )

    markup = InlineKeyboardMarkup(
        inline_keyboard=keyboard
    )

    if edit:
        await message.edit_text(
            text,
            reply_markup=markup,
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            text,
            reply_markup=markup,
            parse_mode="Markdown",
        )


@router.message(F.text == "🎁 Mening o‘yinlarim")
async def my_games(message: Message, state: FSMContext):

    await state.clear()

    await show_games_page(
        message,
        message.from_user.id,
    )


@router.callback_query(F.data.startswith("games_page:"))
async def games_page(callback: CallbackQuery):

    page = int(callback.data.split(":")[1])

    await show_games_page(
        callback.message,
        callback.from_user.id,
        page,
        edit=True,
    )

    await callback.answer()


# ==========================================
# O'YIN ICHKI MENYUSI
# ==========================================

@router.callback_query(F.data.startswith("game:"))
async def game_details(callback: CallbackQuery):

    parts = callback.data.split(":")
    game_id = int(parts[1])
    page = int(parts[2])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Game).where(
                Game.id == game_id,
                Game.owner_id == callback.from_user.id,
            )
        )

        game = result.scalar_one_or_none()

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        count_result = await session.execute(
            select(func.count(Participant.id)).where(
                Participant.game_id == game_id
            )
        )

        participants_count = count_result.scalar_one()

        title = game.title
        status = game.status
        invite_code = game.invite_code

    bot_info = await callback.bot.get_me()

    invite_link = (
        f"https://t.me/{bot_info.username}"
        f"?start=join_{invite_code}"
    )

    status_text = (
        "🟢 Kutilmoqda"
        if status == "waiting"
        else "🎉 Boshlangan"
    )

    text = (
        f"🎁 **{title}**\n\n"
        f"👥 Ishtirokchilar: {participants_count}\n"
        f"📌 Holati: {status_text}\n\n"
        "Kerakli amalni tanlang:"
    )

    keyboard = [
        [
            InlineKeyboardButton(
                text="👥 Ishtirokchilar",
                callback_data=f"participants:{game_id}:{page}",
            )
        ],
        [
            InlineKeyboardButton(
                text="🔗 Taklif havolasini olish",
                callback_data=f"invite:{game_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="📝 Istaklar haqida",
                callback_data=f"wish_info:{game_id}",
            )
        ],
    ]

    if status == "waiting":
        keyboard.append([
            InlineKeyboardButton(
                text="⚙️ O‘yin sozlamalari",
                callback_data=f"settings:{game_id}",
            )
        ])

        keyboard.append([
            InlineKeyboardButton(
                text="🎄 O‘yinni boshlash",
                callback_data=f"start_game:{game_id}:{page}",
            )
        ])

    keyboard.append([
        InlineKeyboardButton(
            text="⬅️ Orqaga",
            callback_data=f"games_page:{page}",
        )
    ])

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=keyboard
        ),
        parse_mode="Markdown",
    )

    await callback.answer()


# ==========================================
# TAKLIF HAVOLASI
# ==========================================

@router.callback_query(F.data.startswith("invite:"))
async def show_invite(callback: CallbackQuery):

    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Game).where(
                Game.id == game_id,
                Game.owner_id == callback.from_user.id,
            )
        )

        game = result.scalar_one_or_none()

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        invite_code = game.invite_code
        title = game.title

    bot_info = await callback.bot.get_me()

    invite_link = (
        f"https://t.me/{bot_info.username}"
        f"?start=join_{invite_code}"
    )

    await callback.message.answer(
        f"🔗 «{title}» o‘yini uchun taklif havolasi:\n\n"
        f"{invite_link}\n\n"
        "Havolani do‘stlaringizga yuboring."
    )

    await callback.answer()


# ==========================================
# ISHTIROKCHILAR
# ==========================================

@router.callback_query(F.data.startswith("participants:"))
async def show_participants(callback: CallbackQuery):

    parts = callback.data.split(":")
    game_id = int(parts[1])
    page = int(parts[2])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Game).where(
                Game.id == game_id,
                Game.owner_id == callback.from_user.id,
            )
        )

        game = result.scalar_one_or_none()

        if game is None:
            await callback.answer(
                "Ruxsat yo‘q.",
                show_alert=True,
            )
            return

        result = await session.execute(
            select(Participant)
            .where(Participant.game_id == game_id)
            .order_by(Participant.id.asc())
        )

        participants = result.scalars().all()

        title = game.title

    if not participants:
        text = "Hali ishtirokchilar yo‘q."
    else:
        text = (
            f"🎅 **{title}**\n"
            f"👥 Ishtirokchilar: {len(participants)}\n\n"
        )

        for index, participant in enumerate(participants, start=1):

            text += f"{index}. {participant.full_name}\n"

            if participant.username:
                text += f"   @{participant.username}\n"

            text += "\n"

    await callback.message.answer(
        text,
        parse_mode="Markdown",
    )

    await callback.answer()


# ==========================================
# O'YINNI BOSHLASH
# ==========================================

@router.callback_query(F.data.startswith("start_game:"))
async def start_game(callback: CallbackQuery):

    parts = callback.data.split(":")
    game_id = int(parts[1])
    page = int(parts[2])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Game).where(
                Game.id == game_id,
                Game.owner_id == callback.from_user.id,
            )
        )

        game = result.scalar_one_or_none()

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        if game.status != "waiting":
            await callback.answer(
                "Bu o‘yin allaqachon boshlangan.",
                show_alert=True,
            )
            return

        result = await session.execute(
            select(Participant).where(
                Participant.game_id == game_id
            )
        )

        participants = result.scalars().all()

        minimum = game.min_participants

        if len(participants) < minimum:
            await callback.answer(
                f"O‘yinni boshlash uchun kamida "
                f"{minimum} nafar ishtirokchi kerak.\n"
                f"Hozir: {len(participants)} nafar.",
                show_alert=True,
            )
            return

        people = [
            {
                "id": p.id,
                "telegram_id": p.telegram_id,
                "full_name": p.full_name,
                "wishlist": p.wishlist,
            }
            for p in participants
        ]

        receivers = people.copy()
        rng = random.SystemRandom()

        while True:
            rng.shuffle(receivers)

            if all(
                giver["id"] != receiver["id"]
                for giver, receiver in zip(people, receivers)
            ):
                break

        assignments = []

        for giver, receiver in zip(people, receivers):

            assignments.append(
                Assignment(
                    game_id=game_id,
                    giver_id=giver["id"],
                    receiver_id=receiver["id"],
                )
            )

        session.add_all(assignments)

        game.status = "started"

        await session.commit()

        game_title = game.title

    sent_count = 0
    failed_count = 0

    for giver, receiver in zip(people, receivers):

        text = (
            f"🎅 Secret Santa o‘yini boshlandi!\n\n"
            f"🎁 O‘yin: {game_title}\n\n"
            f"✨ Siz sovg‘a tayyorlaydigan inson:\n"
            f"👤 {receiver['full_name']}\n\n"
        )

        if receiver["wishlist"]:
            text += (
                f"📝 Uning istaklari:\n"
                f"{receiver['wishlist']}\n\n"
            )
        else:
            text += (
                "📝 Bu ishtirokchi hali istak yozmagan.\n\n"
            )

        text += "🤫 Bu natijani sir saqlang!"

        try:
            await callback.bot.send_message(
                chat_id=giver["telegram_id"],
                text=text,
            )
            sent_count += 1

        except Exception:
            failed_count += 1

    result_text = (
        f"🎉 «{game_title}» o‘yini boshlandi!\n\n"
        f"👥 Ishtirokchilar: {len(people)}\n"
        f"📨 Xabar yuborildi: {sent_count}\n"
        f"⚠️ Xabar yuborilmadi: {failed_count}\n\n"
    )

    if failed_count:
        result_text += (
            "Xabar olmagan ishtirokchilar botga shaxsiy "
            "chat orqali kirib, /start bosishlari kerak. "
            "Taqsimot saqlangan. O‘yinni qayta boshlamang."
        )
    else:
        result_text += (
            "Barcha ishtirokchilarga maxfiy natijalar yuborildi! 🎁"
        )

    await callback.message.answer(result_text)
    await callback.answer("O‘yin boshlandi!")


# ==========================================
# WISHLIST MENYUSI
# ==========================================

def wishlist_keyboard(game_id: int, has_wishlist: bool):

    keyboard = [
        [
            InlineKeyboardButton(
                text="✏️ Istakni yozish / tahrirlash",
                callback_data=f"wish_edit:{game_id}",
            )
        ]
    ]

    if has_wishlist:
        keyboard.append([
            InlineKeyboardButton(
                text="🗑 Istakni o‘chirish",
                callback_data=f"wish_clear:{game_id}",
            )
        ])

    return InlineKeyboardMarkup(
        inline_keyboard=keyboard
    )


@router.message(F.text == "📝 Mening istaklarim")
async def wishlist_menu(
    message: Message,
    state: FSMContext,
):

    await state.clear()

    async with SessionFactory() as session:

        result = await session.execute(
            select(Participant, Game)
            .join(Game, Participant.game_id == Game.id)
            .where(
                Participant.telegram_id == message.from_user.id,
                Game.status == "waiting",
            )
            .order_by(Game.id.desc())
        )

        rows = result.all()

    if not rows:
        await message.answer(
            "Sizda istak yozish mumkin bo‘lgan o‘yin yo‘q."
        )
        return

    keyboard = []

    for participant, game in rows:

        keyboard.append([
            InlineKeyboardButton(
                text=f"🎁 {game.title}",
                callback_data=f"wish:{game.id}",
            )
        ])

    await message.answer(
        "📝 Qaysi o‘yin uchun istaklaringizni "
        "boshqarishni xohlaysiz?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=keyboard
        ),
    )


@router.callback_query(F.data.startswith("wish:"))
async def wishlist_select(callback: CallbackQuery):

    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Participant, Game)
            .join(Game, Participant.game_id == Game.id)
            .where(
                Participant.game_id == game_id,
                Participant.telegram_id == callback.from_user.id,
            )
        )

        row = result.first()

        if row is None:
            await callback.answer(
                "Bu o‘yinda ishtirok etmaysiz.",
                show_alert=True,
            )
            return

        participant, game = row

        if game.status != "waiting":
            await callback.answer(
                "O‘yin boshlangan.",
                show_alert=True,
            )
            return

        old_wishlist = participant.wishlist
        title = game.title

    if old_wishlist:
        text = (
            f"🎁 **{title}**\n\n"
            f"📝 Hozirgi istaklaringiz:\n"
            f"{old_wishlist}\n\n"
            "Istaklaringizni tahrirlashingiz yoki "
            "o‘chirishingiz mumkin."
        )
    else:
        text = (
            f"🎁 **{title}**\n\n"
            "📝 Siz hali istak yozmagansiz.\n\n"
            "Qanday sovg‘a olishni xohlashingizni yozing."
        )

    await callback.message.edit_text(
        text,
        reply_markup=wishlist_keyboard(
            game_id,
            bool(old_wishlist),
        ),
        parse_mode="Markdown",
    )

    await callback.answer()


# ==========================================
# WISHLIST TAHRIRLASH
# ==========================================

@router.callback_query(F.data.startswith("wish_edit:"))
async def wishlist_edit(
    callback: CallbackQuery,
    state: FSMContext,
):

    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Participant, Game)
            .join(Game, Participant.game_id == Game.id)
            .where(
                Participant.game_id == game_id,
                Participant.telegram_id == callback.from_user.id,
            )
        )

        row = result.first()

        if row is None or row.Game.status != "waiting":
            await callback.answer(
                "Istakni o‘zgartirib bo‘lmaydi.",
                show_alert=True,
            )
            return

        title = row.Game.title

    await state.clear()
    await state.update_data(wishlist_game_id=game_id)
    await state.set_state(WishlistState.waiting_for_text)

    cancel_keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=CANCEL_TEXT)]
        ],
        resize_keyboard=True,
    )

    await callback.message.answer(
        f"📝 «{title}» o‘yini uchun istagingizni yozing.\n\n"
        "Masalan:\n"
        "📚 Kitob\n"
        "🎧 Quloqchin\n"
        "☕ Termos\n\n"
        "💡 Aniqroq yozsangiz, sovg‘a tanlash osonroq bo‘ladi.\n"
        "Maksimal uzunlik: 1000 ta belgi.\n\n"
        "Bekor qilish uchun tugmani bosing.",
        reply_markup=cancel_keyboard,
    )

    await callback.answer()


# ==========================================
# WISHLISTNI BEKOR QILISH
# ==========================================

@router.message(WishlistState.waiting_for_text, F.text == CANCEL_TEXT)
async def wishlist_cancel(
    message: Message,
    state: FSMContext,
):

    await state.clear()

    await message.answer(
        "Istak yozish bekor qilindi.",
        reply_markup=get_main_menu(message.from_user.id),
    )


# ==========================================
# WISHLISTNI SAQLASH
# ==========================================

@router.message(WishlistState.waiting_for_text)
async def wishlist_save(
    message: Message,
    state: FSMContext,
):

    wishlist = (message.text or "").strip()

    if not wishlist:
        await message.answer(
            "Iltimos, istaklaringizni matn shaklida yuboring."
        )
        return

    if len(wishlist) > 1000:
        await message.answer(
            "Istaklar 1000 ta belgidan oshmasligi kerak."
        )
        return

    data = await state.get_data()
    game_id = data.get("wishlist_game_id")

    if not game_id:
        await state.clear()
        await message.answer(
            "O‘yin ma'lumoti topilmadi. Qaytadan urinib ko‘ring."
        )
        return

    async with SessionFactory() as session:

        result = await session.execute(
            select(Participant, Game)
            .join(Game, Participant.game_id == Game.id)
            .where(
                Participant.game_id == game_id,
                Participant.telegram_id == message.from_user.id,
            )
        )

        row = result.first()

        if row is None:
            await state.clear()
            await message.answer("Ishtirokchi topilmadi.")
            return

        participant, game = row

        if game.status != "waiting":
            await state.clear()
            await message.answer(
                "O‘yin allaqachon boshlangan. "
                "Istakni o‘zgartirib bo‘lmaydi.",
                reply_markup=get_main_menu(message.from_user.id),
            )
            return

        participant.wishlist = wishlist

        await session.commit()

        game_title = game.title

    await state.clear()

    await message.answer(
        f"✅ Istaklaringiz saqlandi!\n\n"
        f"🎁 O‘yin: {game_title}\n"
        f"📝 Istaklaringiz:\n{wishlist}",
        reply_markup=get_main_menu(message.from_user.id),
    )


# ==========================================
# WISHLISTNI O'CHIRISH
# ==========================================

@router.callback_query(F.data.startswith("wish_clear:"))
async def wishlist_clear(callback: CallbackQuery):

    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Participant, Game)
            .join(Game, Participant.game_id == Game.id)
            .where(
                Participant.game_id == game_id,
                Participant.telegram_id == callback.from_user.id,
            )
        )

        row = result.first()

        if row is None:
            await callback.answer(
                "Ishtirokchi topilmadi.",
                show_alert=True,
            )
            return

        participant, game = row

        if game.status != "waiting":
            await callback.answer(
                "O‘yin boshlangan. Istakni o‘chirib bo‘lmaydi.",
                show_alert=True,
            )
            return

        participant.wishlist = None

        await session.commit()

        title = game.title

    await callback.message.edit_text(
        f"📝 **{title}**\n\n"
        "Istaklaringiz o‘chirildi.\n"
        "Xohlasangiz, yangi istak yozishingiz mumkin.",
        reply_markup=wishlist_keyboard(
            game_id,
            False,
        ),
        parse_mode="Markdown",
    )

    await callback.answer("Istak o‘chirildi!")


# ==========================================
# O'YIN ICHIDAN WISHLIST MA'LUMOTI
# ==========================================

@router.callback_query(F.data.startswith("wish_info:"))
async def wish_info(callback: CallbackQuery):

    game_id = int(callback.data.split(":")[1])

    async with SessionFactory() as session:

        result = await session.execute(
            select(Game).where(
                Game.id == game_id,
                Game.owner_id == callback.from_user.id,
            )
        )

        game = result.scalar_one_or_none()

        if game is None:
            await callback.answer(
                "O‘yin topilmadi.",
                show_alert=True,
            )
            return

        title = game.title

    await callback.message.answer(
        f"📝 **{title}**\n\n"
        "Har bir ishtirokchi o‘z istaklarini "
        "shaxsiy tarzda yozadi.\n\n"
        "🎁 O‘yin boshlanganda har bir ishtirokchiga "
        "o‘zi sovg‘a beradigan insonning istaklari "
        "yuboriladi.\n\n"
        "🔒 Tashkilotchi boshqa ishtirokchilarning "
        "istaklarini alohida ko‘ra olmaydi.",
        parse_mode="Markdown",
    )

    await callback.answer()
