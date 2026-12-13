import json, requests
from config import TG_TOKEN, TG_CHAT

def _kb(buttons):
    return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]})

def send(text):
    if not (TG_TOKEN and TG_CHAT):
        print(f"[telegram skipped] {text}"); return
    requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                  data={"chat_id": TG_CHAT, "text": text[:4000]}, timeout=30)

def send_photo(path, caption, buttons=None):
    """buttons: [[(label, callback_data), ...], ...] shown under the photo."""
    if not (TG_TOKEN and TG_CHAT):
        print("[telegram skipped] photo preview"); return
    data = {"chat_id": TG_CHAT, "caption": caption[:1024]}
    if buttons:
        data["reply_markup"] = _kb(buttons)
    with open(path, "rb") as f:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto", data=data, files={"photo": f}, timeout=60)

def send_video(path, caption, buttons=None):
    """Upload the mp4 itself to Telegram so you can watch it before it goes to Instagram."""
    if not (TG_TOKEN and TG_CHAT):
        print("[telegram skipped] video preview"); return
    data = {"chat_id": TG_CHAT, "caption": caption[:1024], "supports_streaming": "true", "width": 1080, "height": 1920}
    if buttons:
        data["reply_markup"] = _kb(buttons)
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo", data=data, files={"video": f}, timeout=240)
    if not r.ok:
        print(f"[telegram] sendVideo failed: {r.status_code} {r.text[:200]}")
