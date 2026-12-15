
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)

from sqlalchemy import text

from secret_santa.config import DATABASE_URL
from secret_santa.database.models import Base


engine = create_async_engine(
    DATABASE_URL,
    echo=False,
)

SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    async with engine.begin() as connection:

        # Mavjud jadvallarni saqlagan holda yetishmayotganlarini yaratish
        await connection.run_sync(Base.metadata.create_all)

        # Eski games jadvaliga yangi ustunlarni qo'shish
        result = await connection.execute(
            text("PRAGMA table_info(games)")
        )

        columns = {
            row[1]
            for row in result.fetchall()
        }

        if "min_participants" not in columns:
            await connection.execute(
                text(
                    "ALTER TABLE games "
                    "ADD COLUMN min_participants INTEGER NOT NULL DEFAULT 3"
                )
            )

        if "is_closed" not in columns:
            await connection.execute(
                text(
                    "ALTER TABLE games "
                    "ADD COLUMN is_closed BOOLEAN NOT NULL DEFAULT 0"
                )
            )

    print("Database tayyor!")


async def close_db():
    await engine.dispose()
