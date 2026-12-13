import json, os, re
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).parent
DATA = ROOT / "data"
IMAGES = ROOT / "images"
VIDEOS = ROOT / "videos"
DB_PATH = DATA / "posts.db"
ACCOUNTS_PATH = ROOT / "accounts.json"

def secret(name, default=""):
    """Read a secret from the environment, or from SECRETS_JSON (GitHub Actions passes all secrets that way)."""
    if not name:
        return default
    v = os.environ.get(name)
    if not v:
        blob = os.environ.get("SECRETS_JSON")
        if blob:
            try:
                v = json.loads(blob).get(name)
            except ValueError:
                v = None
    return v.strip().strip("\"'").strip() if v else default       # pasted newlines / spaces / quotes break tokens

GEMINI_API_KEY = secret("GEMINI_API_KEY")
GH_REPO = os.environ.get("GITHUB_REPOSITORY", "")
GH_TOKEN = secret("GITHUB_TOKEN")
GH_BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
TG_TOKEN = secret("TELEGRAM_BOT_TOKEN")
TG_CHAT = secret("TELEGRAM_CHAT_ID")
APPROVAL_MODE = os.environ.get("APPROVAL_MODE", "true").lower() == "true"
IG_BASE = "https://graph.instagram.com/v21.0"
FB_BASE = "https://graph.facebook.com/v21.0"

def ig_base(token):
    """Instagram-Login tokens (IGAA...) use graph.instagram.com; Facebook-Login tokens (EAA...) use graph.facebook.com."""
    return FB_BASE if (token or "").startswith("EAA") else IG_BASE
MEDIA_BASE_URL = os.environ.get("MEDIA_BASE_URL", "")

def load_accounts(only_enabled=False):
    raw = json.loads(ACCOUNTS_PATH.read_text(encoding="utf-8"))["accounts"]
    out = {}
    for key, a in raw.items():
        if not re.fullmatch(r"[a-z0-9_]{1,20}", key):
            raise ValueError(f"Account key '{key}' must be lowercase letters/digits/_ (max 20 chars)")
        a = dict(a)
        a.setdefault("enabled", True)
        a.setdefault("name", key)
        a.setdefault("handle", "@" + key)
        if only_enabled and not a["enabled"]:
            continue
        out[key] = a
    return out

def creds(acc):
    """(instagram user id, access token) for an account."""
    return secret(acc.get("ig_user_id_secret")), secret(acc.get("ig_token_secret"))
