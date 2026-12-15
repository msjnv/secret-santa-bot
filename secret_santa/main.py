
import asyncio
import logging

from aiogram import Bot, Dispatcher

from secret_santa.config import BOT_TOKEN

from secret_santa.database.db import (
    init_db,
    close_db,
)

from secret_santa.middlewares import UserRegistrationMiddleware

from secret_santa.subscription import (
    SubscriptionMiddleware,
    router as subscription_router,
)

from secret_santa.handlers.start import router as start_router
from secret_santa.handlers.games import router as games_router
from secret_santa.handlers.admin import router as admin_router
from secret_santa.handlers.management import router as management_router


async def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    if not BOT_TOKEN:
        raise ValueError(
            "BOT_TOKEN topilmadi! .env faylini tekshiring."
        )

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    try:
        await init_db()
        print("Database tayyor!")

        # Majburiy obuna tekshiruvi
        dp.message.outer_middleware(
            SubscriptionMiddleware()
        )

        # Foydalanuvchilarni ro'yxatdan o'tkazish
        dp.message.middleware(
            UserRegistrationMiddleware()
        )

        dp.callback_query.middleware(
            UserRegistrationMiddleware()
        )

        # Routerlarni ulash
        dp.include_router(subscription_router)
        dp.include_router(start_router)
        dp.include_router(games_router)
        dp.include_router(admin_router)
        dp.include_router(management_router)

        print("Secret Santa bot ishga tushdi!")

        await dp.start_polling(bot)

    finally:
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
