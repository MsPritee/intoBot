# Tech News → Instagram bot

Flow: `sources.py` → `rank.py` → `db.py` (dedupe) → `gemini_gen.py` → `image_gen.py` → `publish.py` → Telegram.

## Phase 0 (one-time setup)
1. Instagram **Professional** account (Business or Creator). Create a Meta developer app, add the
   *Instagram API with Instagram Login* product, add yourself as a tester, and generate a **long-lived token**
   with `instagram_business_basic` + `instagram_business_content_publish`. Note your IG user ID.
2. Gemini API key from Google AI Studio (free tier).
3. Telegram: create a bot with @BotFather, get your chat ID (message the bot, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates`).
4. Create a **public** GitHub repo (Instagram must fetch `raw.githubusercontent.com` URLs), push this project.

## Local test (no posting)
    pip install -r requirements.txt
    cp .env.example .env    # fill in GEMINI_API_KEY at least
    python main.py dry-run  # prints topic + caption, writes images/<ts>.jpg

## Go live
Repo → Settings → Secrets and variables → Actions:
- Secrets: `GEMINI_API_KEY`, `IG_USER_ID`, `IG_ACCESS_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GH_PAT`
  (fine-grained PAT, repo permission *Secrets: read/write*, used only by the token-refresh workflow)
- Variables: `APPROVAL_MODE=true` (set `false` after ~2 weeks), `BRAND_NAME=@yourhandle`

Daily run is 03:30 UTC = 9:00 AM IST. With approval mode on, the bot sends a preview to Telegram, then you open
Actions → "Daily post" → Run workflow → `approve` (publish) or `discard`.

## Notes
- Optional branding: drop `assets/logo.png`, `assets/font-bold.ttf`, `assets/font-regular.ttf`.
- Token refresh runs on the 1st and 15th; the token must be at least 24h old and not expired.
- Reddit often blocks cloud IPs (403) - the bot just skips it. RSS + Hacker News still work.
- Insights are collected a day after posting; topics similar to your high-reach posts get a ranking bonus
  once you have 5+ posts with data.
- Instagram limits API publishing to ~100 posts / 24h; you're nowhere near that.
