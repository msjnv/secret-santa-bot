from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from sqlalchemy import select, func

from secret_santa.config import ADMIN_IDS
from secret_santa.database.db import SessionFactory
from secret_santa.database.models import User, Game, RequiredChat

router = Router()


class ChatManagement(StatesGroup):
    waiting_for_add = State()
    waiting_for_delete = State()


admin_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📊 Statistika")],
        [KeyboardButton(text="📢 Obuna kanallari")],
        [KeyboardButton(text="➕ Kanal/guruh qo‘shish")],
        [KeyboardButton(text="➖ Kanal/guruh o‘chirish")],
        [KeyboardButton(text="⬅️ Asosiy menyu")],
    ],
    resize_keyboard=True,
)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


@router.message(Command("admin"))
@router.message(F.text == "⚙️ Admin paneli")
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Sizda ruxsat yo‘q.")
        return

    await state.clear()

    await message.answer(
        "⚙️ ADMIN PANELI\n\n"
        "Kerakli bo‘limni tanlang:",
        reply_markup=admin_menu,
    )


@router.message(F.text == "📊 Statistika")
async def admin_statistics(message: Message):
    if not is_admin(message.from_user.id):
        return

    async with SessionFactory() as session:
        users_count = await session.scalar(
            select(func.count()).select_from(User)
        )

        games_count = await session.scalar(
            select(func.count()).select_from(Game)
        )

        active_games = await session.scalar(
            select(func.count()).select_from(Game).where(
                Game.status == "waiting"
            )
        )

        chats_count = await session.scalar(
            select(func.count()).select_from(RequiredChat)
        )

    await message.answer(
        "📊 BOT STATISTIKASI\n\n"
        f"👥 Foydalanuvchilar: {users_count or 0}\n"
        f"🎅 Jami o‘yinlar: {games_count or 0}\n"
        f"🟢 Kutilayotgan o‘yinlar: {active_games or 0}\n"
        f"📢 Majburiy obunalar: {chats_count or 0}",
        reply_markup=admin_menu,
    )


@router.message(F.text == "📢 Obuna kanallari")
async def list_required_chats(message: Message):
    if not is_admin(message.from_user.id):
        return

    async with SessionFactory() as session:
        result = await session.execute(
            select(RequiredChat).order_by(RequiredChat.title)
        )
        chats = result.scalars().all()

    if not chats:
        await message.answer(
            "Hozircha majburiy obuna kanallari mavjud emas.",
            reply_markup=admin_menu,
        )
        return

    text = "📢 MAJBURIY OBUNALAR:\n\n"

    for index, chat in enumerate(chats, start=1):
        text += (
            f"{index}. {chat.title}\n"
            f"🆔 ID: {chat.chat_id}\n"
            f"🔗 {chat.invite_link or 'Havola mavjud emas'}\n\n"
        )

    await message.answer(text, reply_markup=admin_menu)


@router.message(F.text == "➕ Kanal/guruh qo‘shish")
async def add_chat_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(ChatManagement.waiting_for_add)

    await message.answer(
        "📢 Kanal yoki guruh username'ini yoki ID raqamini yuboring.\n\n"
        "Masalan: @my_channel\n"
        "Yoki: -1001234567890\n\n"
        "Avval botni shu kanal/guruhga administrator qilib qo‘shing."
    )


@router.message(ChatManagement.waiting_for_add)
async def add_chat_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    chat_input = (message.text or "").strip()

    try:
        chat = await message.bot.get_chat(chat_input)

        bot_info = await message.bot.get_me()
        bot_member = await message.bot.get_chat_member(
            chat_id=chat.id,
            user_id=bot_info.id,
        )

        if bot_member.status not in ("administrator", "creator"):
            await message.answer(
                "❌ Bot ushbu kanal yoki guruhda administrator emas."
            )
            return

        if chat.username:
            invite_link = f"https://t.me/{chat.username}"
        else:
            invite_link = await message.bot.export_chat_invite_link(
                chat.id
            )

        async with SessionFactory() as session:
            existing = await session.get(RequiredChat, chat.id)

            if existing:
                await message.answer("Bu kanal/guruh oldin qo‘shilgan.")
                await state.clear()
                return

            required_chat = RequiredChat(
                chat_id=chat.id,
                title=chat.title or "Nomsiz chat",
                username=chat.username,
                invite_link=invite_link,
                chat_type=str(chat.type),
            )

            session.add(required_chat)
            await session.commit()

        await message.answer(
            "✅ Majburiy obuna muvaffaqiyatli qo‘shildi!\n\n"
            f"📢 Nomi: {chat.title}\n"
            f"🆔 ID: {chat.id}\n"
            f"🔗 Havola: {invite_link}",
            reply_markup=admin_menu,
        )

        await state.clear()

    except Exception as error:
        print("Kanal qo‘shish xatosi:", error)

        await message.answer(
            "❌ Kanal/guruhni qo‘shib bo‘lmadi.\n\n"
            "Tekshiring:\n"
            "1. Chat username yoki ID to‘g‘rimi?\n"
            "2. Bot administrator qilinganmi?\n"
            "3. Botda taklif havolasi yaratish huquqi bormi?"
        )


@router.message(F.text == "➖ Kanal/guruh o‘chirish")
async def delete_chat_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(ChatManagement.waiting_for_delete)

    await message.answer(
        "O‘chirmoqchi bo‘lgan kanal/guruhning ID raqamini yuboring.\n\n"
        "ID raqamini «📢 Obuna kanallari» bo‘limidan topasiz."
    )


@router.message(ChatManagement.waiting_for_delete)
async def delete_chat_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    try:
        chat_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("ID raqami noto‘g‘ri. Qayta kiriting.")
        return

    async with SessionFactory() as session:
        chat = await session.get(RequiredChat, chat_id)

        if chat is None:
            await message.answer("Bunday kanal/guruh topilmadi.")
            return

        await session.delete(chat)
        await session.commit()

    await state.clear()

    await message.answer(
        "✅ Majburiy obuna ro‘yxatidan o‘chirildi.",
        reply_markup=admin_menu,
    )


@router.message(F.text == "⬅️ Asosiy menyu")
async def back_to_main(message: Message, state: FSMContext):
    await state.clear()

    from secret_santa.keyboards.main_menu import get_main_menu

    await message.answer(
        "Asosiy menyu:",
        reply_markup=get_main_menu(message.from_user.id),
    )
