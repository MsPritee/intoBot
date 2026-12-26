# Instagram Studio bot (v5)

Telegram wizard -> Gemini writes everything -> image / carousel / reel is rendered -> you review in Telegram ->
Instagram. Fixed daily slots post by themselves; /post is for urgent posts.

## Files you edit
- `accounts.json` - channels, content types, daily schedule (see below)
- `categories.json` - look of each series (colours, icon, template, reel layout, keywords)
- `topics/*.txt` - one topic per line for evergreen types (SQL, Python...). Empty list = Gemini suggests topics.
- `assets/music/<mood>/` - royalty-free tracks; `assets/logo_<channel>.png`; `assets/font-*.ttf`

## accounts.json
    "timezone": "Asia/Kolkata",
    "accounts": { "code": {
        "enabled": true, "name": "Code Daily", "handle": "@x", "niche": "...", "language": "Hinglish ...", "voice": "...",
        "ig_user_id_secret": "IG_USER_ID_CODE", "ig_token_secret": "IG_TOKEN_CODE",
        "review": true,                 # every post waits for your OK (keep true during the 1-month test)
        "autopost_after_min": 0,        # >0: a scheduled post nobody answered is posted after N minutes
        "types": { "sql": { "label": "SQL Tip", "engine": "evergreen", "topics_file": "topics/sql.txt",
                            "code_lang": "sql", "category": "sql", "badge": "SQL TIP",
                            "formats": ["image","carousel","reel"], "music_mood": "lofi" },
                   "news": { "engine": "news", "include": ["python","sql"], "formats": ["image","carousel"] } },
        "schedule": [ {"at": "09:00", "type": "sql", "format": "reel", "days": ["mon","wed","fri"]},
                      {"at": "19:30", "type": "news", "format": "image"} ] } }
- `engine`: `news` (trending feeds, filtered by include/exclude) or `evergreen` (topic list / Gemini / your own topic).
- `code_lang`: `sql` or `python` - Gemini's snippet is RUN before posting; broken code is never posted.
- `badge` + series number: "SQL TIP #12". `category` picks colours/template from categories.json.
- A slot is valid for 3 hours after its time (late GitHub ticks still post it) and is tried at most twice per day.

## Telegram
/post (wizard) - /post <channel> - /now <channel> - /topic <channel> <type> <format> <text> - /reel - /reeldry
/approve /discard /next /posted - /status /report /health /templates /insights
Review buttons: Post now - Schedule (1h / 8 PM / 9 AM) - Caption (shorter / funny / redo) - Style - Music - New topic - Discard.

## Music
Instagram's own audio library cannot be used by an API bot. Options: royalty-free tracks from `assets/music/<mood>/`,
no music, or "Instagram audio (manual)": the bot sends the reel + caption, you post it from the app with Instagram's audio
and press "Maine post kar diya".

## Scheduler
`.github/workflows/post.yml` (workflow name: Studio) runs every 30 minutes (GitHub may delay a tick by 10-30 min). Each tick: posts items you scheduled,
auto-posts unanswered slot posts (if enabled), then creates any slot whose time has come. Add a channel = 2 secrets + an entry.

## Reels need Node + FFmpeg
Only reel runs install them (the `plan` step decides). Locally: install FFmpeg, `cd video && npm install`.

## Maths reels (Video Studio, phase 1)
A channel type with `"engine": "math"` makes the base-10 multiplication-trick reel (numbers 11-19, left box / right box,
"1 zero = 1 seat" rule, 3 solved examples, recap, comment-bait challenge). Fully automatic, 60-85 s, 1080x1920.

Pipeline: `vstudio/mathengine.py` (all numbers + asserted answers) -> `vstudio/narration.py` (Hinglish lines; the voice reads numbers
as Hindi words) -> `vstudio/tts.py` (Gemini TTS, one clip per beat, cached) -> `vstudio/timeline.py` (audio-first timing, cues,
karaoke word times) -> `vstudio/audio.py` (voice + sfx + music ducked under the voice, loudness normalised) ->
`video/math.html` (the "Neon Math" style kit) -> `video/render.js` (Puppeteer frames + a layout self-check) -> FFmpeg -> `vstudio/qa.py`.

- Gemini writes only the hook line, title, caption and hashtags; it never writes a number (digits in the hook or the challenge
  answer in the caption are rejected). If Gemini is down, template copy is used and the video is still made.
- Every video is reviewed first: QA result, "Answer: ..." as a pinned-comment suggestion, Music / Caption / New topic / Discard buttons.
  A video with a QA *error* is never auto-posted, even when review is off.
- Voice (free): `video.tts` is a chain, default `"edge,gemini"`: the free Microsoft Edge neural voices first (no key, `pip install edge-tts`),
  Gemini TTS as the backup. `/voicetest` plays the voices of the first provider; put the one you like in `video.edge_voice`
  (`hi-IN-MadhurNeural` male, `hi-IN-SwaraNeural` female) or `video.voice` (Gemini). `video.rate` ("+10%") speeds the voice up.
  Hindi voices get the Hindi words in Devanagari (`vstudio/devanagari.py`); English words stay in Latin. Captions on screen stay Roman.
  Gemini's free TTS allows only a few requests, so it is only the backup.
- `video.examples`: 3 (default, ~75 s) or 4 (~85 s). `video.sfx`: tiny pop/ding sounds on every reveal.
- Offline test (no Gemini voice): `TTS_PROVIDER=fake python main.py dry-run math`.
- Number pairs already used by a channel are never reused (until all combinations are exhausted).
- Render time: ~8 frames/s in my test, so a 85 s video at 30 fps is ~5-6 min on a fast PC and roughly 8-14 min on GitHub's runner.
  `video.fps: 24` cuts ~20%. Fonts: add `assets/font-bold.ttf` (e.g. Poppins Bold / Montserrat ExtraBold, both free) for the intended look.

## Branding (v6.1)
`/brand` in Telegram: the bot asks for the handle, the background initials and the channel name; you reply. Values go to
`data/brand.json` and override accounts.json. A channel whose handle is still a sample (`@your...handle`) never produces a real post.
See GUIDE.md for the full usage guide.
