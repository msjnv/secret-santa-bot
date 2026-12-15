
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from secret_santa.config import ADMIN_IDS


def get_main_menu(user_id: int):
    keyboard = [
        [
            KeyboardButton(text="🎅 Yangi o‘yin"),
        ],
        [
            KeyboardButton(text="🎁 Mening o‘yinlarim"),
        ],
        [
            KeyboardButton(text="📝 Mening istaklarim"),
        ],
    ]

    if user_id in ADMIN_IDS:
        keyboard.append([
            KeyboardButton(text="⚙️ Admin paneli"),
        ])

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
    )
