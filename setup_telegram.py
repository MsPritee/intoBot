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
cmds = [("status", "Accounts, pending posts, last post"), ("post", "Make a post now: /post [account|all]"),
        ("approve", "Publish pending post: /approve [account]"), ("discard", "Drop pending post: /discard [account]"),
        ("next", "Reject topic, make another: /next [account]"), ("templates", "Preview all post styles: /templates [account]"), ("reel", "Make a reel: /reel [account|all]"), ("reeldry", "Test render, nothing saved: /reeldry [account]"), ("rapprove", "Upload reviewed reel: /rapprove [account]"), ("rdiscard", "Drop pending reel"), ("rnext", "Reject topic, new reel"), ("insights", "Collect likes/reach"), ("help", "Show commands")]
r = requests.post(f"{base}/setMyCommands", json={"commands": [{"command": c, "description": d} for c, d in cmds]})
print("setMyCommands:", r.json())
