"""Usage: python main.py <command> [account|all|auto]
Extra inputs are read from the environment: TYPE FORMAT TEMPLATE MUSIC TOPIC ARG
create : make (alias run) | dry-run | due (scheduler tick)
review : approve | discard | next | schedule | caption | restyle | music | posted
other  : status | templates | insights | report | health | voicetest | brand | plan"""
import json, os, sys, time, traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
import config, db, studio, notify, publish, categories, image_gen
from vstudio import tts, narration, brand as vbrand

def env(name):
    return os.environ.get(name, "").strip()

# ------------------------------------------------------------------ choosing accounts / defaults
def resolve(arg, accounts, only_pending=False, quiet=False):
    """'all' -> every enabled account; 'auto'/'' -> the only pending one; else a named account."""
    say = (lambda m: None) if quiet else notify.send
    arg = (arg or "auto").lower()
    pend = lambda k: studio.pending_path(k).exists()
    if arg == "all":
        keys = [k for k, a in accounts.items() if a["enabled"]]
        return [k for k in keys if pend(k)] if only_pending else keys
    if arg == "auto":
        pending = [k for k in accounts if pend(k)]
        if len(pending) == 1:
            return pending
        say("Which account? Pending: " + (", ".join(pending) or "none") + "\nUse e.g. /approve " + (pending[0] if pending else "tech"))
        return []
    if arg not in accounts:
        say(f"Unknown account '{arg}'. Available: {', '.join(accounts)}"); return []
    return [arg]

def default_target(acc, type_key="", fmt=""):
    """When /post is used without choosing type/format: first schedule slot, or first type that allows the format."""
    if type_key and not fmt:
        fmt = next((s["format"] for s in acc["schedule"] if s["type"] == type_key), None) or \
              (acc["types"][type_key]["formats"][0] if type_key in acc["types"] else "image")
    elif fmt and not type_key:
        type_key = next((t for t, c in acc["types"].items() if fmt in c["formats"]), next(iter(acc["types"])))
    elif not type_key and not fmt:
        s = acc["schedule"][0]; type_key, fmt = s["type"], s["format"]
    return type_key, fmt

# ------------------------------------------------------------------ scheduler
def due_slots(accounts, now=None):
    """Schedule slots whose time has come (and not yet done today). A slot stays valid for `window_h` hours (default 3),
    so a late GitHub cron tick still posts it; each slot is tried at most twice a day."""
    now = now or config.now_utc()
    for key, acc in accounts.items():
        if not acc["enabled"]:
            continue
        local = now.astimezone(ZoneInfo(acc["timezone"]))
        for i, slot in enumerate(acc["schedule"]):
            days = [d.lower()[:3] for d in slot.get("days", [])]
            if days and local.strftime("%a").lower()[:3] not in days:
                continue
            h, m = (int(x) for x in slot["at"].split(":"))
            start = local.replace(hour=h, minute=m, second=0, microsecond=0)
            if not (start <= local < start + timedelta(hours=slot.get("window_h", 3))):
                continue
            sid, day = f"{i}-{slot['at']}-{slot['type']}-{slot['format']}", local.date().isoformat()
            attempts, done = db.slot_state(key, day, sid)
            if not done and attempts < 2:
                yield key, acc, slot, day, sid

def publish_due_pending(accounts, now):
    """Posts items you scheduled, and (if autopost_after_min is set) scheduled-slot posts nobody answered."""
    for key, acc in accounts.items():
        p = studio.load_pending(key)
        if not p or p.get("manual"):
            continue
        why = None
        if p.get("publish_at") and now >= datetime.fromisoformat(p["publish_at"]):
            why = "Posted ✅ (scheduled)"
        elif acc.get("autopost_after_min") and p.get("from_slot") and not p.get("publish_at"):
            age = (now - datetime.fromisoformat(p["created_at"])).total_seconds() / 60
            if age >= acc["autopost_after_min"]:
                why = f"Auto-posted ✅ (no reply in {acc['autopost_after_min']} min)"
        if why:
            try:
                studio.approve(key, acc, prefix=why)
            except Exception as e:
                traceback.print_exc(); notify.send(f"❌ [{acc['name']}] scheduled publish failed: {e}")

def run_due(accounts):
    now = config.now_utc()
    publish_due_pending(accounts, now)
    failed = False
    for key, acc, slot, day, sid in list(due_slots(accounts, now)):
        db.slot_begin(key, day, sid)
        try:
            if studio.create(key, acc, slot["type"], slot["format"], slot.get("template", "auto"), slot.get("music", "auto"),
                             from_slot=True):
                db.slot_done(key, day, sid)
        except Exception as e:
            failed = True; traceback.print_exc()
            notify.send(f"❌ [{acc['name']}] scheduled {slot['type']}/{slot['format']} failed: {e}")
    return failed

# ------------------------------------------------------------------ plan (does this run need Node + FFmpeg?)
def needs_render(accounts):
    action, fmt = env("ACTION") or "due", env("FORMAT")
    arg = env("ACCOUNT") or "auto"
    if action == "due":
        return any(s["format"] == "reel" for _, _, s, _, _ in due_slots(accounts))
    if action in ("make", "run", "dry-run"):
        return any(default_target(accounts[k], env("TYPE"), fmt)[1] == "reel" for k in resolve("all" if arg == "auto" else arg, accounts, quiet=True))
    if action in ("next", "restyle"):
        return any((studio.load_pending(k) or {}).get("format") == "reel" for k in resolve(arg, accounts, True, quiet=True))
    return False

def needs_ffmpeg(accounts):
    """FFmpeg alone (no Node): voice samples and music swaps. Every rendering run needs it too."""
    action = env("ACTION") or "due"
    if action == "voicetest":
        return True
    if action == "music":
        return any((studio.load_pending(k) or {}).get("format") == "reel" for k in resolve(env("ACCOUNT") or "auto", accounts, True, quiet=True))
    return needs_render(accounts)

# ------------------------------------------------------------------ info commands
def status(accounts):
    lines = ["📊 Bot status"]
    for key, acc in accounts.items():
        n, last = db.summary(key)
        p = studio.load_pending(key)
        pend = "no" if not p else f"YES ({p['format']}" + (f", scheduled {p['publish_at'][:16]}Z" if p.get("publish_at") else "") + ")"
        slots = ", ".join(f"{s['at']} {s['type']}/{s['format']}" for s in acc["schedule"])
        lines.append(f"{'🟢' if acc['enabled'] else '⚪'} {key} ({acc['name']}) {acc['handle']}{' ⚠️ sample handle: /brand' if config.placeholder_handle(key, acc['handle']) else ''}\n   pending: {pend} | posted: {n} | last: {last or '-'}\n   daily: {slots}")
    notify.send("\n".join(lines)); print("\n".join(lines))

def preview_templates(accounts, arg):
    key = arg if arg in accounts else next((k for k, a in accounts.items() if a["enabled"]), next(iter(accounts)))
    acc, cfg = accounts[key], categories.load()
    for ck, c in cfg["categories"].items():
        cat, s = categories.get(ck, cfg), c["sample"]
        code = image_gen.code_dict(dict(code=s["code"], code_lang=s["lang"], note=s.get("note", ""), output=s.get("output", ""))) if s.get("code") else None
        img = image_gen.render(s["title"], s["bullets"], "" if code else "Sample Source", config.IMAGES / "previews" / f"{key}-{ck}.jpg",
                               name=acc["name"], handle=acc["handle"], category=cat, series_no=12, cta=acc.get("cta"),
                               logo=studio.logo_for(key), code=code)
        kws = ", ".join(c.get("keywords", [])[:6]) or "(chosen by content type)" if code else ", ".join(c.get("keywords", [])[:6]) or "everything else"
        notify.send_photo(img, f"🎨 {cat['label']} · image template '{cat['template']}' · reel layout '{cat['video']}'\nUsed for: {kws}")
        print(f"[templates] {img}")

def voicetest(accounts):
    """Sends the same sample line in several Gemini voices to Telegram so you can listen and pick one."""
    import subprocess
    acc = next((a for a in accounts.values() if a["enabled"]), next(iter(accounts.values())))
    vcfg = {**acc.get("video", {}), **next((t.get("video", {}) for t in acc["types"].values() if t.get("engine") == "math"), {})}
    style = vcfg.get("style") or tts.DEFAULT_STYLE
    text = narration.spoken_text(narration.speak("Namaste dosto! Aaj ka trick: {a} guna {b}. Left box {left}, right box {right}. Answer {answer}!",
                                                 a=16, b=14, left=22, right=24, answer=224))
    provider = tts.chain(vcfg.get("tts"))[0]
    voices = [v.strip() for v in (env("ARG") or ",".join(tts.default_voices(provider))).split(",") if v.strip()]
    key = "edge_voice" if provider == "edge" else "voice"
    notify.send(f"🎙 Voice test ({provider}): {len(voices)} voices.\nSunke batao kaunsi chahiye (accounts.json → video.{key}).")
    for v in voices:
        wav, d = tts.synth(text, v, style, provider, rate=vcfg.get("rate", "+0%"))
        m4a = wav.with_suffix(".m4a")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(m4a)], check=True)
        notify.send_audio(m4a, f"{v} ({d:.1f}s)")

RULES = {"handle": "letters, numbers, . or _ (2-30), like @mathmagic", "initials": "1 to 3 letters/numbers, like MM",
         "name": "2 to 30 characters, like Math Magic"}

def brand_preview(key, acc):
    cat = categories.get("math")
    img = image_gen.render("Aapka Title Yahan Aayega", ["Channel ka naam upar pill mein dikhta hai", "Handle neeche wali bar mein dikhta hai",
                           "Series ka number badge mein"], "", config.IMAGES / "previews" / f"brand-{key}.jpg", name=acc["name"],
                           handle=acc["handle"], category=cat, series_no=1, logo=studio.logo_for(key))
    notify.send_photo(img, f"🖼 Post ka look\nHandle: {acc['handle']}\nChannel name: {acc['name']}")
    mock = vbrand.video_mock(acc, cat, config.IMAGES / "previews" / f"brand-{key}-video.jpg")
    notify.send_photo(mock, f"🎬 Video ka look\nBackground initials: {acc['initials']}\nHandle: top-left aur last screen par")

def set_brand(key, acc, arg):
    """ARG = 'handle=@x' | 'initials=MM' | 'name=Math Magic' | 'preview'."""
    field, _, value = (arg or "preview").partition("=")
    if field in config.BRAND_FIELDS:
        clean = config.clean_brand(field, value)
        if not clean:
            notify.send(f"❌ '{value}' chalega nahi. {field}: {RULES[field]}"); return
        data = config.brand_overrides(); data.setdefault(key, {})[field] = clean
        config.BRAND_PATH.parent.mkdir(exist_ok=True)
        config.BRAND_PATH.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        acc[field] = clean
        notify.send(f"✅ [{key}] {field} = {clean}")
    elif field != "preview":
        notify.send(f"Unknown branding field '{field}'. Use handle, initials ya name."); return
    if config.placeholder_handle(key, acc["handle"]):
        notify.send(f"⚠️ [{key}] handle abhi sample hai ({acc['handle']}). /brand se apna handle set karo, warna video nahi banegi.")
    brand_preview(key, acc)

def collect_insights(accounts):
    for r in db.needs_metrics():
        acc = accounts.get(r["account"]) or next(iter(accounts.values()))
        try:
            db.save_metrics(r["id"], publish.insights(config.creds(acc)[1], r["ig_media_id"]))
        except Exception as e:
            print(f"[insights] {r['ig_media_id']}: {e}")

def report():
    rows = db.report(30)
    if not rows:
        notify.send("📈 No insights yet. Numbers are collected about a day after each post."); return
    lines = ["📈 Last 30 days (average per post)"]
    for r in rows:
        lines.append(f"• {r['account']}/{r['ctype'] or 'news'} · {r['kind']}: {r['n']} posts · reach {int(r['reach'] or 0)} · "
                     f"likes {int(r['likes'] or 0)} · saves {int(r['saves'] or 0)}")
    lines.append("\nTip: keep the formats and types at the top; make fewer of the bottom ones.")
    notify.send("\n".join(lines))

def health(accounts):
    lines = ["🩺 Health check"]
    for key, acc in accounts.items():
        if not acc["enabled"]:
            continue
        uid, tok = config.creds(acc)
        if not (uid and tok):
            lines.append(f"❌ {key}: secrets {acc.get('ig_user_id_secret')} / {acc.get('ig_token_secret')} are missing"); continue
        try:
            r = requests.get(f"{config.ig_base(tok)}/{uid}", params={"fields": "username", "access_token": tok}, timeout=30)
            j = r.json()
            lines.append(f"✅ {key}: token works (@{j['username']})" if r.ok else f"❌ {key}: {j.get('error', {}).get('message', r.text[:120])}")
        except Exception as e:
            lines.append(f"❌ {key}: {e}")
    notify.send("\n".join(lines))

# ------------------------------------------------------------------ dispatcher
def main(cmd, arg):
    accounts = config.load_accounts()
    studio.migrate_legacy(accounts)
    cmd = {"run": "make"}.get(cmd, cmd)
    if cmd == "plan":
        out = f"render={str(needs_render(accounts)).lower()}\nffmpeg={str(needs_ffmpeg(accounts)).lower()}"
        print(out)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(out + "\n")
        return
    if cmd == "status":    return status(accounts)
    if cmd == "templates": return preview_templates(accounts, arg)
    if cmd == "insights":  return collect_insights(accounts)
    if cmd == "report":    return report()
    if cmd == "voicetest": return voicetest(accounts)
    if cmd == "brand":
        keys = resolve("all" if (arg or "auto") == "auto" else arg, accounts)
        if "=" in env("ARG") and (arg or "auto") in ("auto", "all"):          # a value is always for ONE named channel
            return notify.send("Kaunsa channel? /brand bhejo aur channel chuno.")
        for key in keys:
            set_brand(key, accounts[key], env("ARG"))
        return
    if cmd == "health":    return health(accounts)
    if cmd == "due":
        if run_due(accounts):
            sys.exit(1)
        return
    if cmd in ("make", "dry-run"):
        keys = resolve("all" if (arg or "auto") == "auto" else arg, accounts)
    else:
        keys = resolve(arg, accounts, only_pending=cmd != "next")
    failed = False
    for key in keys:
        acc = accounts[key]
        try:
            if cmd in ("make", "dry-run"):
                t, f = default_target(acc, env("TYPE"), env("FORMAT"))
                studio.create(key, acc, t, f, env("TEMPLATE") or "auto", env("MUSIC") or "auto", custom=env("TOPIC") or None, dry=cmd == "dry-run")
            elif cmd == "approve":  studio.approve(key, acc)
            elif cmd == "discard":  studio.discard(key, acc)
            elif cmd == "next":     studio.next_topic(key, acc)
            elif cmd == "schedule": studio.schedule(key, acc, env("ARG") or "1h")
            elif cmd == "caption":  studio.edit_caption(key, acc, env("ARG") or "redo")
            elif cmd == "restyle":  studio.restyle(key, acc, env("ARG") or "auto")
            elif cmd == "music":    studio.change_music(key, acc, env("ARG") or "auto")
            elif cmd == "posted":   studio.posted_manually(key, acc)
            else:
                notify.send(f"Unknown command '{cmd}'")
        except Exception as e:
            failed = True; traceback.print_exc()
            notify.send(f"❌ [{acc['name']}] {cmd} failed: {e}")
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    _cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    try:
        main(_cmd, sys.argv[2] if len(sys.argv) > 2 else "")
    except SystemExit:
        raise
    except Exception as e:                       # info commands (status, voicetest, report...) used to fail silently
        traceback.print_exc()
        notify.send(f"❌ '{_cmd}' failed:\n{type(e).__name__}: {str(e)[:900]}")
        sys.exit(1)
