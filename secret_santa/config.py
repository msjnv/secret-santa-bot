
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError(".env faylida BOT_TOKEN topilmadi!")

ADMIN_IDS = {
    int(admin_id.strip())
    for admin_id in os.getenv("ADMIN_IDS", "").split(",")
    if admin_id.strip().isdigit()
}

DATABASE_URL = os.getenv(
   if os.getenv("DATABASE_URL"):
    DATABASE_URL = os.getenv("DATABASE_URL")
elif Path("/data").is_dir():
    DATABASE_URL = "sqlite+aiosqlite:////data/secret_santa.db"
else:
    DATABASE_URL = f"sqlite+aiosqlite:///{BASE_DIR / 'secret_santa.db'}"
)
