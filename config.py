import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).parent
DATA = ROOT / "data"
IMAGES = ROOT / "images"
DB_PATH = DATA / "posts.db"
PENDING_PATH = DATA / "pending.json"

def env(key, default=""):
    return os.environ.get(key, default)

GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")
IG_USER_ID = env("IG_USER_ID")
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")
IG_BASE = "https://graph.instagram.com/v21.0"
GH_REPO = env("GITHUB_REPOSITORY")
GH_TOKEN = env("GITHUB_TOKEN")
GH_BRANCH = env("GITHUB_REF_NAME", "main")
TG_TOKEN = env("TELEGRAM_BOT_TOKEN")
TG_CHAT = env("TELEGRAM_CHAT_ID")
APPROVAL_MODE = env("APPROVAL_MODE", "true").lower() == "true"
BRAND = env("BRAND_NAME", "@yourhandle")
