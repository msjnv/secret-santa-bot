
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Integer,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def current_time():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
    )

    full_name: Mapped[str] = mapped_column(String(150))

    username: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
    )


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    owner_id: Mapped[int] = mapped_column(BigInteger)

    title: Mapped[str] = mapped_column(String(150))

    invite_code: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="waiting",
    )

    min_participants: Mapped[int] = mapped_column(
        Integer,
        default=3,
        server_default="3",
    )

    is_closed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="0",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
    )


class Participant(Base):
    __tablename__ = "participants"

    __table_args__ = (
        UniqueConstraint(
            "game_id",
            "telegram_id",
            name="uq_game_participant",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"),
    )

    telegram_id: Mapped[int] = mapped_column(BigInteger)

    full_name: Mapped[str] = mapped_column(String(150))

    username: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    wishlist: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_time,
    )


class Assignment(Base):
    __tablename__ = "assignments"

    __table_args__ = (
        UniqueConstraint(
            "game_id",
            "giver_id",
            name="uq_game_giver",
        ),
        UniqueConstraint(
            "game_id",
            "receiver_id",
            name="uq_game_receiver",
        ),
        UniqueConstraint(
            "game_id",
            "giver_id",
            "receiver_id",
            name="uq_game_assignment",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"),
    )

    giver_id: Mapped[int] = mapped_column(
        ForeignKey("participants.id", ondelete="CASCADE"),
    )

    receiver_id: Mapped[int] = mapped_column(
        ForeignKey("participants.id", ondelete="CASCADE"),
    )


class RequiredChat(Base):
    __tablename__ = "required_chats"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
    )

    title: Mapped[str] = mapped_column(String(150))

    username: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    invite_link: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    chat_type: Mapped[str] = mapped_column(String(30))
