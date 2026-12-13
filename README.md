# Multi-account Tech News → Instagram bot

Flow per account: sources → rank → topic filter → dedupe → Gemini → image → GitHub upload → Telegram preview → approve → Instagram.

## Files you edit
- `accounts.json` - one entry per Instagram account (name, handle, niche, language, secret names, filters, palette).
- GitHub secrets - for each account add two secrets named in `accounts.json` (`ig_user_id_secret`, `ig_token_secret`).

## Add an account
1. Add its secrets (e.g. `IG_USER_ID_AI`, `IG_TOKEN_AI`) in repo Settings → Secrets → Actions.
2. In `accounts.json` set `"enabled": true` and fill name, handle, include/exclude keywords, feeds.
3. Push. Telegram: `/post ai`.
If you give an account a different `post_hour_utc`, add that hour to the `cron` line in `.github/workflows/post.yml`.

## Telegram
Buttons under every preview: ✅ Approve · 🔄 Another topic · 🗑 Discard.
Commands: /status /post [account|all] /approve [account] /discard [account] /next [account] /insights /help
(they need the Cloudflare Worker in `cloudflare-worker/worker.js`; see its setup steps).

## CLI (same actions as buttons)
    python main.py status | run [account|all] | approve [account] | discard [account] | next [account] | dry-run [account]

## Post styles (series)
Every post is put in a **category**; each category always uses the same template, colours, icon and label
(e.g. "AI UPDATE #12"), so followers recognise the post type at a glance.

- `categories.json` - the categories: label, template, icon, colours, keywords (edit freely).
- `templates/` - the layouts: `headline`, `center`, `split`, `card`, `minimal`.
- Classification: keyword score (title hit = 2, summary hit = 1, x category weight). No match -> the account's `default_category`.
- Per account in `accounts.json`: `"categories": [...]` limits which categories it uses, `"default_category"` is the fallback.
- Preview every style with your account's name/handle: Telegram `/templates [account]`, or `python main.py templates tech`
  (also saves the images in `images/previews/`).
- New template: add `templates/t_<name>.py` with `render(ctx)`, register it in `templates/__init__.py`, set `"template"` in `categories.json`.
- Logos: `assets/logo_<account>.png` (per account) or `assets/logo.png`.

## Reels (automatic video)
Pipeline: topic -> Gemini writes hook / 3-4 points / outro / caption / hashtags -> `video/reel.html` (HTML+CSS scenes,
same category colours/icon/label/#number as the image posts) -> Puppeteer captures every frame -> FFmpeg encodes MP4
(1080x1920, 30fps, H.264 + AAC) -> the MP4 is sent to Telegram for review -> you decide -> Instagram Reel.

- Telegram: /reel [account|all] · /reeldry [account] (test render, nothing saved) · /rapprove · /rdiscard · /rnext
  (the preview also has buttons: Upload to Instagram / Another topic / Discard).
- Workflow: Actions -> "Reel" (dry-run, make, approve, discard, next).
- `reel_approval: true` in accounts.json = every reel needs your OK (keep it for the whole testing month).
- Two video layouts, chosen per category in categories.json (`"video": "focus"` one point at a time, `"stack"` cards pile up).
- Asset packs (all optional): `assets/backgrounds/*.jpg` (slow zoom behind the scenes), `assets/music/*.mp3`
  (random track, fades out; without it the reel has a silent audio track), `assets/font-bold.ttf`, `assets/logo_<account>.png`.
  Only use music you are allowed to use.
- Hosting: the MP4 + cover are committed to `media/` in your repo and deleted after upload/discard.
  Set the repository variable `MEDIA_BASE_URL` to your Cloudflare Worker URL so Instagram gets proper video headers.
- Local test: install FFmpeg + Node, `cd video && npm install`, then `python main.py reel-dry-run tech`
  (the MP4 lands in `videos/`). You can also open `video/reel.html` in a browser to watch the sample animation live.
