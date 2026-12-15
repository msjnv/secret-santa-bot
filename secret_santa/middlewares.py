from aiogram import BaseMiddleware
from sqlalchemy import select

from secret_santa.database.db import SessionFactory
from secret_santa.database.models import User


class UserRegistrationMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler,
        event,
        data,
    ):
        telegram_user = getattr(event, "from_user", None)

        if telegram_user:
            async with SessionFactory() as session:
                user = await session.get(
                    User,
                    telegram_user.id,
                )

                if user is None:
                    user = User(
                        telegram_id=telegram_user.id,
                        full_name=telegram_user.full_name,
                        username=telegram_user.username,
                    )
                    session.add(user)
                else:
                    user.full_name = telegram_user.full_name
                    user.username = telegram_user.username

                await session.commit()

        return await handler(event, data)
