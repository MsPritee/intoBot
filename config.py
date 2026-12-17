import json, os, re
from datetime import datetime, timezone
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
MEDIA_BASE_URL = os.environ.get("MEDIA_BASE_URL", "")
IG_BASE = "https://graph.instagram.com/v21.0"
FB_BASE = "https://graph.facebook.com/v21.0"
ALL_FORMATS = ["image", "carousel", "reel"]

def ig_base(token):
    """Instagram-Login tokens (IGAA...) use graph.instagram.com; Facebook-Login tokens (EAA...) use graph.facebook.com."""
    return FB_BASE if (token or "").startswith("EAA") else IG_BASE

def now_utc():
    return datetime.now(timezone.utc)

def load_accounts(only_enabled=False):
    """Reads accounts.json and fills in defaults. v4 files (no 'types'/'schedule') keep working."""
    doc = json.loads(ACCOUNTS_PATH.read_text(encoding="utf-8"))
    out = {}
    for key, a in doc["accounts"].items():
        if not re.fullmatch(r"[a-z0-9_]{1,14}", key):
            raise ValueError(f"Account key '{key}': lowercase letters/digits/_ only, max 14 chars")
        a = dict(a)
        a.setdefault("enabled", True)
        a.setdefault("name", key)
        a.setdefault("handle", "@" + key)
        a.setdefault("timezone", doc.get("timezone", "Asia/Kolkata"))
        if only_enabled and not a["enabled"]:
            continue
        types = a.get("types") or {"news": {"label": "News", "engine": "news"}}
        for tk, t in types.items():
            if not re.fullmatch(r"[a-z0-9_]{1,12}", tk):
                raise ValueError(f"Type key '{tk}' (account {key}): lowercase letters/digits/_ only, max 12 chars")
            t.setdefault("engine", "news")
            t.setdefault("label", tk)
            t.setdefault("formats", ["reel"] if t["engine"] == "math" else ALL_FORMATS)
            t.setdefault("template", "auto")
        a["types"] = types
        first = next(iter(types))
        a.setdefault("schedule", [{"at": "09:00", "type": first, "format": "image"}])
        a["review"] = a.get("review", a.get("approval", True))
        a["reel_review"] = a.get("reel_review", a.get("reel_approval", a["review"]))
        out[key] = a
    return out

def type_cfg(acc, type_key):
    """Account settings merged with the content type's own (type wins)."""
    t = acc["types"][type_key]
    return {**{k: v for k, v in acc.items() if k not in ("types", "schedule")}, **t, "type": type_key}

def creds(acc):
    """(instagram user id, access token) for an account."""
    return secret(acc.get("ig_user_id_secret")), secret(acc.get("ig_token_secret"))
