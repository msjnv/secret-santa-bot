
from aiogram import BaseMiddleware, Router, F
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from sqlalchemy import select

from secret_santa.config import ADMIN_IDS
from secret_santa.database.db import SessionFactory
from secret_santa.database.models import RequiredChat
from secret_santa.keyboards.main_menu import get_main_menu


router = Router()

CHECK_TEXT = "🔄 Obunani tekshirish"


class SubscriptionMiddleware(BaseMiddleware):

    async def __call__(self, handler, event, data):

        if not isinstance(event, Message):
            return await handler(event, data)

        user = event.from_user

        if not user:
            return await handler(event, data)

        # Adminlar uchun obuna shart emas
        if user.id in ADMIN_IDS:
            return await handler(event, data)

        # Bazadan majburiy kanallarni olish
        async with SessionFactory() as session:
            result = await session.execute(
                select(RequiredChat)
            )
            chats = result.scalars().all()

        if not chats:
            return await handler(event, data)

        missing = []

        # Obunani tekshirish
        for chat in chats:
            try:
                member = await event.bot.get_chat_member(
                    chat_id=chat.chat_id,
                    user_id=user.id,
                )

                is_member = (
                    member.status in (
                        "member",
                        "administrator",
                        "creator",
                    )
                    or (
                        member.status == "restricted"
                        and getattr(member, "is_member", False)
                    )
                )

                if not is_member:
                    missing.append(chat)

            except Exception as error:
                print(
                    f"Obuna tekshirish xatosi: {error}"
                )

                await event.answer(
                    "⚠️ Obunani tekshirib bo‘lmadi.\n"
                    "Bot kanal administrator ekanini tekshiring."
                )
                return

        # Hali obuna bo'lmagan kanallar mavjud
        if missing:

            buttons = []

            for chat in missing:
                link = chat.invite_link

                if not link and chat.username:
                    link = (
                        "https://t.me/"
                        + chat.username.lstrip("@")
                    )

                if link:
                    buttons.append([
                        InlineKeyboardButton(
                            text=f"📢 {chat.title}",
                            url=link,
                        )
                    ])

            inline_keyboard = InlineKeyboardMarkup(
                inline_keyboard=buttons
            )

            check_keyboard = ReplyKeyboardMarkup(
                keyboard=[
                    [
                        KeyboardButton(
                            text=CHECK_TEXT
                        )
                    ]
                ],
                resize_keyboard=True,
            )

            if event.text == CHECK_TEXT:
                await event.answer(
                    "❌ Hali barcha kanallarga obuna bo‘lmagansiz.",
                    reply_markup=check_keyboard,
                )
            else:
                await event.answer(
                    "🔒 Botdan foydalanish uchun quyidagi "
                    "kanallarga obuna bo‘ling:",
                    reply_markup=check_keyboard,
                )

            if buttons:
                await event.answer(
                    "👇 Obuna bo‘lish uchun tugmani bosing:",
                    reply_markup=inline_keyboard,
                )

            return

        # Barcha kanallarga obuna bo'lgan
        return await handler(event, data)


@router.message(F.text == CHECK_TEXT)
async def check_subscription(message: Message):

    await message.answer(
        "✅ Obunangiz tasdiqlandi!\n"
        "Botdan foydalanishingiz mumkin.",
        reply_markup=get_main_menu(message.from_user.id),
    )
