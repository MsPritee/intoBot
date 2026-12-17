import json, requests
from config import TG_TOKEN, TG_CHAT

def _kb(buttons):
    return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]})

def _ok():
    if not (TG_TOKEN and TG_CHAT):
        return False
    return True

def _post(method, **kw):
    r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/{method}", timeout=240, **kw)
    if not r.ok:
        print(f"[telegram] {method} failed: {r.status_code} {r.text[:200]}")
    return r

def send(text, buttons=None):
    if not _ok():
        print(f"[telegram skipped] {text}"); return
    data = {"chat_id": TG_CHAT, "text": text[:4000]}
    if buttons:
        data["reply_markup"] = _kb(buttons)
    _post("sendMessage", data=data)

def send_photo(path, caption, buttons=None):
    """buttons: [[(label, callback_data), ...], ...] shown under the photo."""
    if not _ok():
        print("[telegram skipped] photo preview"); return
    data = {"chat_id": TG_CHAT, "caption": caption[:1024]}
    if buttons:
        data["reply_markup"] = _kb(buttons)
    with open(path, "rb") as f:
        _post("sendPhoto", data=data, files={"photo": f})

def send_video(path, caption, buttons=None):
    """Upload the mp4 itself so you can watch it before it goes to Instagram."""
    if not _ok():
        print("[telegram skipped] video preview"); return
    data = {"chat_id": TG_CHAT, "caption": caption[:1024], "supports_streaming": "true", "width": 1080, "height": 1920}
    if buttons:
        data["reply_markup"] = _kb(buttons)
    with open(path, "rb") as f:
        _post("sendVideo", data=data, files={"video": f})

def send_media_group(paths, caption=""):
    """A carousel preview: up to 10 photos swipeable in one message."""
    if not _ok():
        print("[telegram skipped] carousel preview"); return
    paths = list(paths)[:10]
    media = [{"type": "photo", "media": f"attach://p{i}", **({"caption": caption[:1024]} if i == 0 and caption else {})}
             for i in range(len(paths))]
    files = {f"p{i}": open(p, "rb") for i, p in enumerate(paths)}
    try:
        _post("sendMediaGroup", data={"chat_id": TG_CHAT, "media": json.dumps(media)}, files=files)
    finally:
        for f in files.values():
            f.close()

def send_audio(path, caption):
    if not _ok():
        print(f"[telegram skipped] audio {caption}"); return
    with open(path, "rb") as f:
        _post("sendAudio", data={"chat_id": TG_CHAT, "caption": caption[:200], "title": caption[:60]}, files={"audio": f})
