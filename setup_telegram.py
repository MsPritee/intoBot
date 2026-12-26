"""One-time: point Telegram at your Cloudflare Worker and install the command menu.
Usage: python setup_telegram.py https://your-worker.your-name.workers.dev
Needs TELEGRAM_BOT_TOKEN and WEBHOOK_SECRET in .env (or the environment)."""
import os, sys, requests
from config import secret

token, wh_secret = secret("TELEGRAM_BOT_TOKEN"), os.environ.get("WEBHOOK_SECRET", "")
if len(sys.argv) < 2 or not token or not wh_secret:
    sys.exit(__doc__)
base = f"https://api.telegram.org/bot{token}"
r = requests.post(f"{base}/setWebhook", json={"url": sys.argv[1].rstrip("/") + "/webhook", "secret_token": wh_secret,
                                              "allowed_updates": ["message", "callback_query"]})
print("setWebhook:", r.json())
cmds = [("post", "Studio: choose channel, type, format, style, music"), ("now", "Make the default post now: /now [channel]"),
        ("topic", "Your own topic: /topic channel type format text"), ("reel", "Make a reel: /reel [channel]"),
        ("reeldry", "Test render, nothing saved"), ("approve", "Publish the pending post"), ("discard", "Drop the pending post"),
        ("next", "Reject topic, make another"), ("posted", "Mark a manual-audio reel as posted"), ("status", "Channels, pending, schedule"),
        ("report", "Which posts perform best"), ("health", "Check Instagram tokens"), ("templates", "Preview all post styles"),
        ("brand", "Set handle, background initials, channel name"), ("guide", "How to use this bot"), ("runs", "Last GitHub runs and errors"), ("voicetest", "Hear the maths-video voices"), ("insights", "Collect likes/reach"), ("help", "Show commands")]
r = requests.post(f"{base}/setMyCommands", json={"commands": [{"command": c, "description": d} for c, d in cmds]})
print("setMyCommands:", r.json())
