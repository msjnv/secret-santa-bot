
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from sqlalchemy import select

from secret_santa.database.db import SessionFactory
from secret_santa.database.models import Game, Participant
from secret_santa.keyboards.main_menu import get_main_menu


router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) > 1 and parts[1].startswith("join_"):

        invite_code = parts[1][5:]

        async with SessionFactory() as session:

            result = await session.execute(
                select(Game).where(
                    Game.invite_code == invite_code
                )
            )

            game = result.scalar_one_or_none()

            if game is None:
                await message.answer(
                    "❌ Bu taklif havolasi mavjud emas yoki eskirgan."
                )
                return

            # O‘yin boshlanganmi?
            if game.status != "waiting":
                await message.answer(
                    "🎄 Bu o‘yin allaqachon boshlangan. "
                    "Yangi ishtirokchilar qabul qilinmaydi."
                )
                return

            # Tashkilotchi qabulni yopganmi?
            if game.is_closed:
                await message.answer(
                    "🔒 Bu o‘yinga yangi ishtirokchilar "
                    "qabul qilish vaqtincha yopilgan."
                )
                return

            # Foydalanuvchi oldin qo‘shilganmi?
            result = await session.execute(
                select(Participant).where(
                    Participant.game_id == game.id,
                    Participant.telegram_id == message.from_user.id,
                )
            )

            participant = result.scalar_one_or_none()

            if participant:
                await message.answer(
                    f"ℹ️ Siz «{game.title}» o‘yiniga "
                    "allaqachon qo‘shilgansiz!"
                )
                return

            participant = Participant(
                game_id=game.id,
                telegram_id=message.from_user.id,
                full_name=message.from_user.full_name,
                username=message.from_user.username,
            )

            session.add(participant)
            await session.commit()

            game_title = game.title

        await message.answer(
            f"🎉 Siz «{game_title}» Secret Santa o‘yiniga "
            "muvaffaqiyatli qo‘shildingiz!\n\n"
            "🎁 O‘yin boshlanishini kuting."
        )
        return

    await message.answer(
        "🎅 Secret Santa botiga xush kelibsiz!\n\n"
        "Do‘stlaringiz bilan maxfiy sovg‘a "
        "almashishni tashkil qiling.",
        reply_markup=get_main_menu(message.from_user.id),
    )
