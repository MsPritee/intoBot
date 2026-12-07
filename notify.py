import requests
from config import TG_TOKEN, TG_CHAT

def send(text):
    if not (TG_TOKEN and TG_CHAT):
        print(f"[telegram skipped] {text}"); return
    requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                  data={"chat_id": TG_CHAT, "text": text[:4000]}, timeout=30)

def send_photo(path, caption):
    if not (TG_TOKEN and TG_CHAT):
        print("[telegram skipped] photo preview"); return
    with open(path, "rb") as f:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto",
                      data={"chat_id": TG_CHAT, "caption": caption[:1024]}, files={"photo": f}, timeout=60)
