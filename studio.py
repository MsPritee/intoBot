"""Studio: create a post (image / carousel / reel) -> send for review -> restyle / change music / rewrite caption /
schedule -> publish. One pending item per account lives in data/pending_<account>.json."""
import json, random, secrets, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import config, db, engines, gemini_gen, codecheck, categories, image_gen, video_gen, hosting, publish, notify
from vstudio import pipeline as vpipeline

FMT_NAMES = {"image": "Image", "carousel": "Carousel", "reel": "Reel"}
REEL_LAYOUTS = ("focus", "stack", "code")

# ------------------------------------------------------------------ pending item
def pending_path(key):
    return config.DATA / f"pending_{key}.json"

def load_pending(key):
    pp = pending_path(key)
    if not pp.exists():
        return None
    p = json.loads(pp.read_text())
    if "format" not in p:                                # pending item written by v1-v3
        p.update(format="image", urls=[p.get("image_url", "")], repo_paths=[], type="", pack=None)
    return p

def save_pending(key, p):
    config.DATA.mkdir(exist_ok=True)
    pending_path(key).write_text(json.dumps(p))

def migrate_legacy(accounts):
    """v4 kept reels in reelpending_<account>.json; v1-v3 kept one pending.json."""
    first = next(iter(accounts))
    old = config.DATA / "pending.json"
    if old.exists() and not pending_path(first).exists():
        old.rename(pending_path(first))
    for key in accounts:
        rp = config.DATA / f"reelpending_{key}.json"
        if rp.exists() and not pending_path(key).exists():
            d = json.loads(rp.read_text())
            d.update(format="reel", urls=[d.pop("video_url", "")], type="", pack=None)
            save_pending(key, d); rp.unlink()

def logo_for(key):
    p = config.ROOT / "assets" / f"logo_{key}.png"
    return p if p.exists() else config.ROOT / "assets" / "logo.png"

def new_stamp():
    return time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)     # unique file names, even within one second

def cleanup(paths, keep=()):
    for rp in paths or []:
        if rp not in keep:                                                  # never delete files that are still in use
            hosting.delete(rp)

# ------------------------------------------------------------------ review message
def review_buttons(key, fmt, manual=False):
    if manual:
        return [[("✅ Maine post kar diya", f"mm:{key}")], [("🎵 Music", f"mu:{key}:m"), ("✏️ Caption", f"cp:{key}:m")],
                [("🔄 New topic", f"nx:{key}"), ("🗑 Discard", f"no:{key}")]]
    rows = [[("✅ Post now", f"ok:{key}"), ("🕘 Schedule", f"sc:{key}:{fmt[0]}")],
            [("✏️ Caption", f"cp:{key}:{fmt[0]}"), ("🎨 Style", f"tp:{key}:{fmt[0]}")]]
    if fmt == "reel":
        rows[1].append(("🎵 Music", f"mu:{key}:r"))
    rows.append([("🔄 New topic", f"nx:{key}"), ("🗑 Discard", f"no:{key}")])
    return rows

def send_review(key, acc, p, files, note=""):
    fmt = p["format"]
    label = p["label"] + (f" #{p['series_no']}" if p.get("series_no") else "")
    head = (f"👀 [{acc['name']}] {acc['handle']}\n🏷 {label} · {FMT_NAMES[fmt]} · {p.get('template', 'auto')}"
            + (f" · 🎵 {p.get('music_name') or p.get('music', '')}" if fmt == "reel" else "")
            + (" · 🔇 no voice-over (text reel)" if fmt == "reel" and (p.get("pack") or {}).get("kind") != "math" and not p.get("music_file") else "")
            + (f" · {int(p['pack']['duration'])}s" if (p.get("pack") or {}).get("duration") else "") + f"\n{p['title']}" + (f"\n{note}" if note else ""))
    buttons = review_buttons(key, fmt, p.get("manual", False))
    if fmt == "image":
        notify.send_photo(files[0], head, buttons)
    elif fmt == "reel":
        notify.send_video(files[0], head, buttons)
    else:
        notify.send_media_group(files)
        notify.send(head, buttons)
    if p.get("manual"):
        notify.send("📱 Manual audio mode: is video ko phone mein save karo, Instagram app mein post banate waqt apna audio "
                    "chuno, neeche wala caption paste karo. Phir 'Maine post kar diya' dabao.")
    notify.send(f"Caption for [{acc['name']}]:\n\n{p['caption']}")
    if p.get("first_comment"):
        notify.send(f"📌 Post hone ke baad ye pinned comment daalo:\n{p['first_comment']}")

# ------------------------------------------------------------------ content + rendering
def make_pack(topic, acc, tcfg, fmt):
    feedback = None
    for _ in range(3):
        pack = gemini_gen.generate_pack(topic, acc, tcfg, fmt, feedback)
        if not pack.get("code"):
            return pack
        ok, out = codecheck.verify(pack["code_lang"], pack["code"], pack.get("setup", ""))
        if ok:                                           # only snippets that really run are posted
            pack["output"] = out
            return pack
        print(f"[codecheck] snippet failed: {out}")
        feedback = out
    raise RuntimeError(f"Code snippet failed verification 3 times: {feedback}")

def resolve_music(music, mood):
    """-> (track path or None, display name). 'manual'/'none' = silent track."""
    if music in ("manual", "none"):
        return None, "none" if music == "none" else "your Instagram audio"
    track = video_gen.pick_music(mood if music == "auto" else music)
    return track, (track.stem[:24] if track else "none")

def render_files(key, acc, fmt, pack, topic, cat, series_no, template, track, stamp):
    """Returns (files, cover_or_None)."""
    src = pack.get("source", "")
    logo = logo_for(key)
    if fmt == "image":
        f = image_gen.render(pack["title"], pack["points"][:3], src, config.IMAGES / f"{key}-{stamp}.jpg", name=acc["name"],
                             handle=acc["handle"], category=cat, series_no=series_no, cta=acc.get("cta"), logo=logo,
                             template=template, code=image_gen.code_dict(pack))
        return [f], None
    if fmt == "carousel":
        return image_gen.render_carousel(pack, src, config.IMAGES / f"{key}-{stamp}", stamp, acc["name"], acc["handle"],
                                         cat, series_no, acc.get("cta"), logo, template), None
    mp4, cover = video_gen.render(pack, topic, acc, cat, series_no, config.VIDEOS / f"{key}-{stamp}.mp4",
                                  logo=logo, layout=template if template in REEL_LAYOUTS else None, music=track)
    return [mp4], cover

def upload_all(files, cover):
    urls, paths = [], []
    for f in files:
        u, rp = hosting.upload(f); urls.append(u); paths.append(rp)
    cu = None
    if cover:
        cu, rp = hosting.upload(cover); paths.append(rp)
    return urls, cu, paths

# ------------------------------------------------------------------ create
def create(key, acc, type_key, fmt, template="auto", music="auto", custom=None, from_slot=False, dry=False):
    """Returns True when the run is finished (post queued, or nothing to do), False on a usage error."""
    name = acc["name"]
    if type_key not in acc["types"]:
        notify.send(f"[{name}] unknown content type '{type_key}'. Available: {', '.join(acc['types'])}"); return False
    allowed = acc["types"][type_key]["formats"]
    if fmt not in allowed:
        notify.send(f"[{name}] '{type_key}' cannot be a {fmt}. Allowed: {', '.join(allowed)}"); return False
    if not dry and config.placeholder_handle(key, acc["handle"]):
        notify.send(f"🎨 [{name}] ka handle abhi '{acc['handle']}' (sample) hai. Pehle apna branding set karo: handle ka naam aur "
                    f"video ke background ke initials.", [[("🎨 Set branding", f"b1:{key}")]])
        return True
    if load_pending(key) and not dry:
        notify.send(f"⏸ [{name}] a post is still waiting for your decision - skipped. Use /approve, /discard or /next."); return True
    topic, tcfg = engines.pick(key, acc, type_key, custom)
    if not topic:
        notify.send(f"[{name}] No fresh topic for '{type_key}'."); return True
    print(f"[{key}] {type_key}/{fmt} topic: {topic['title']}")
    if tcfg["engine"] == "math":
        return create_math(key, acc, type_key, tcfg, topic, music, from_slot, dry)
    pack = make_pack(topic, acc, tcfg, fmt)
    cat_key = tcfg.get("category") or categories.classify(topic, tcfg)
    cat = categories.get(cat_key)
    if tcfg.get("badge"):
        cat["label"] = tcfg["badge"]
    series_no = db.next_series_no(key, cat_key, type_key if tcfg.get("badge") else None) if cat["numbered"] else None
    track, music_name = (resolve_music(music, tcfg.get("music_mood", "auto")) if fmt == "reel" else (None, ""))
    stamp = new_stamp()
    files, cover = render_files(key, acc, fmt, pack, topic, cat, series_no, template, track, stamp)
    manual = fmt == "reel" and music == "manual"
    p = dict(format=fmt, type=type_key, title=topic["title"], topic={k: topic.get(k, "") for k in ("title", "url", "source", "fingerprint")},
             pack=pack, cat_key=cat_key, label=cat["label"], series_no=series_no, template=template, music=music,
             music_name=music_name, music_file=str(track.relative_to(config.ROOT)) if track else "", manual=manual,
             caption=pack["caption"], created_at=config.now_utc().isoformat(), from_slot=from_slot, publish_at=None,
             urls=[], cover_url=None, repo_paths=[])
    if dry:
        send_review(key, acc, {**p, "label": "🧪 DRY RUN · " + p["label"]}, files)
        return True
    if not manual:
        p["urls"], p["cover_url"], p["repo_paths"] = upload_all(files, cover)
    review = acc["reel_review"] if fmt == "reel" else acc["review"]
    p["row"] = db.add(key, topic["title"], topic["url"], topic["fingerprint"], status="pending" if (review or manual) else "posting",
                      category=cat_key, kind=fmt, ctype=type_key, template=template)
    if review or manual:
        save_pending(key, p)
        send_review(key, acc, p, files)
    else:
        media_id = publish_pending(acc, p)
        finish(key, acc, p, media_id, "Posted ✅")
    return True

def create_math(key, acc, type_key, tcfg, topic, music, from_slot, dry):
    """Maths reel: numbers from the math engine, narration from templates, Gemini only for hook/caption/hashtags."""
    plan, seed = topic["math"]["plan"], topic["math"]["seed"]
    cat_key = tcfg.get("category") or "math"
    cat = categories.get(cat_key)
    if tcfg.get("badge"):
        cat["label"] = tcfg["badge"]
    series_no = db.next_series_no(key, cat_key, type_key if tcfg.get("badge") else None) if cat["numbered"] else None
    try:
        copy = gemini_gen.generate_math_copy(plan, acc, tcfg)
    except Exception as e:                                   # Gemini down? the video can still be made with template copy
        print(f"[gemini] math copy failed: {e}"); copy = None
    copy = copy or gemini_gen.default_math_copy(plan)
    vcfg = {**acc.get("video", {}), **tcfg.get("video", {})}
    track, music_name = resolve_music(music, tcfg.get("music_mood", "auto"))
    res = vpipeline.make(plan, random.Random(seed), copy, acc, vcfg, cat, series_no, config.VIDEOS, new_stamp(),
                         music=track, logo=logo_for(key))
    cta = plan["cta"]
    pack = dict(kind="math", title=copy["title"], points=[], outro="", caption_body=copy["caption_body"], hashtags=copy["hashtags"],
                source="", caption=copy["caption"], duration=res["duration"], answer=cta["answer"])
    a = res.get("audio") or {"voice": "?", "loudness": None}
    audio_note = f"🔊 voice: {a['voice']} · loudness {a['loudness']:.0f} dB" if a["loudness"] is not None else "🔇 NO AUDIO TRACK"
    note = audio_note + "\n" + (("⚠️ QA: " + "; ".join(f"{lvl}: {m}" for lvl, m in res["qa"])) if res["qa"] else "✅ QA passed")
    manual = music == "manual"
    p = dict(format="reel", type=type_key, title=topic["title"], topic={k: topic.get(k, "") for k in ("title", "url", "source", "fingerprint")},
             pack=pack, cat_key=cat_key, label=cat["label"], series_no=series_no, template="auto", music=music, music_name=music_name,
             music_file=str(track.relative_to(config.ROOT)) if track else "", manual=manual, caption=pack["caption"],
             created_at=config.now_utc().isoformat(), from_slot=from_slot, publish_at=None, urls=[], cover_url=None, repo_paths=[],
             qa=res["qa"], first_comment=f"Answer: {cta['a']} × {cta['b']} = {cta['answer']} ✅", stem_path="", video_path="")
    if dry:
        send_review(key, acc, {**p, "label": "🧪 DRY RUN · " + p["label"]}, [res["mp4"]], note=note)
        return True
    p["urls"], p["cover_url"], paths = upload_all([res["mp4"]], res["cover"])
    _, stem_path = hosting.upload(res["stem"])               # voice+sfx only: lets the music be swapped without re-rendering
    p.update(repo_paths=paths + [stem_path], stem_path=stem_path, video_path=paths[0])
    review = acc["reel_review"] or manual or any(lvl == "error" for lvl, _ in res["qa"])   # a failed QA never auto-posts
    p["row"] = db.add(key, topic["title"], topic["url"], topic["fingerprint"], status="pending" if review else "posting",
                      category=cat_key, kind="reel", ctype=type_key, template="auto")
    if review:
        save_pending(key, p)
        send_review(key, acc, p, [res["mp4"]], note=note)
    else:
        finish(key, acc, p, publish_pending(acc, p), "Posted ✅")
    return True

# ------------------------------------------------------------------ publish & friends
def publish_pending(acc, p):
    uid, tok = config.creds(acc)
    if p["format"] == "image":
        return publish.publish(uid, tok, p["urls"][0], p["caption"])
    if p["format"] == "carousel":
        return publish.publish_carousel(uid, tok, p["urls"], p["caption"])
    return publish.publish_reel(uid, tok, p["urls"][0], p["caption"], p.get("cover_url"))

def finish(key, acc, p, media_id, prefix):
    db.mark_posted(p["row"], media_id)
    cleanup(p.get("repo_paths"))
    if pending_path(key).exists():
        pending_path(key).unlink()
    notify.send(f"{prefix} [{acc['name']}] {FMT_NAMES[p['format']]}: {p.get('title', '')}")

def approve(key, acc, prefix="Posted ✅"):
    p = load_pending(key)
    if not p:
        notify.send(f"[{acc['name']}] nothing pending."); return
    if p.get("manual"):
        notify.send(f"[{acc['name']}] ye reel manual-audio mode mein hai: phone se post karke 'Maine post kar diya' dabao."); return
    finish(key, acc, p, publish_pending(acc, p), prefix)       # on failure the item stays pending

def posted_manually(key, acc):
    p = load_pending(key)
    if not p:
        notify.send(f"[{acc['name']}] nothing pending."); return
    finish(key, acc, p, "manual", "Marked as posted manually ✅")

def discard(key, acc):
    p = load_pending(key)
    if not p:
        notify.send(f"[{acc['name']}] nothing pending."); return
    db.delete(p["row"]); cleanup(p.get("repo_paths")); pending_path(key).unlink()
    notify.send(f"🗑 [{acc['name']}] pending post discarded.")

def next_topic(key, acc):
    p = load_pending(key)
    if not p:
        notify.send(f"[{acc['name']}] nothing pending."); return
    db.reject(p["row"]); cleanup(p.get("repo_paths")); pending_path(key).unlink()   # rejected topic never comes back
    create(key, acc, p.get("type") or next(iter(acc["types"])), p["format"], p.get("template", "auto"), p.get("music", "auto"))

def schedule(key, acc, arg):
    p = load_pending(key)
    if not p:
        notify.send(f"[{acc['name']}] nothing pending."); return
    tz = ZoneInfo(acc["timezone"]); now = config.now_utc().astimezone(tz)
    if arg == "1h":
        when = now + timedelta(hours=1)
    else:
        hour = {"8pm": 20, "9am": 9}.get(arg)
        if hour is None:
            notify.send("Schedule options: 1h, 8pm, 9am"); return
        when = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if when <= now:
            when += timedelta(days=1)
    p["publish_at"] = when.astimezone(ZoneInfo("UTC")).isoformat()
    save_pending(key, p)
    notify.send(f"🕘 [{acc['name']}] scheduled for {when.strftime('%a %d %b, %I:%M %p')} ({acc['timezone']}). "
                f"It posts automatically (checked every 30 min). /discard cancels it.")

def edit_caption(key, acc, mode):
    p = load_pending(key)
    if not p or not p.get("pack"):
        notify.send(f"[{acc['name']}] no editable post pending."); return
    tcfg = config.type_cfg(acc, p["type"]) if p.get("type") in acc["types"] else {**acc}
    body = gemini_gen.rewrite_caption(p["pack"], acc, tcfg, mode)
    pack = p["pack"]; pack["caption_body"] = body
    pack["caption"] = p["caption"] = gemini_gen.compose_caption(body, pack.get("source", ""), pack["hashtags"])
    save_pending(key, p)
    notify.send(f"✏️ New caption for [{acc['name']}] ({mode}):\n\n{p['caption']}", [[("✅ Post now", f"ok:{key}"), ("✏️ Again", f"cp:{key}:{'m' if p.get('manual') else p['format'][0]}")]])

def _rebuild(key, acc, p):
    topic, pack = p["topic"], p["pack"]
    cat = categories.get(p["cat_key"])
    tcfg = config.type_cfg(acc, p["type"])
    if tcfg.get("badge"):
        cat["label"] = tcfg["badge"]
    return topic, pack, cat

def restyle(key, acc, template):
    p = load_pending(key)
    if not p or not p.get("pack"):
        notify.send(f"[{acc['name']}] no restylable post pending (it was made by an older version)."); return
    if p["pack"].get("kind") == "math":
        notify.send(f"[{acc['name']}] maths reels have one style for now - use 🎵 Music, ✏️ Caption or 🔄 New topic."); return
    topic, pack, cat = _rebuild(key, acc, p)
    track = (config.ROOT / p["music_file"]) if p.get("music_file") else None
    stamp = new_stamp()
    files, cover = render_files(key, acc, p["format"], pack, topic, cat, p.get("series_no"), template, track, stamp)
    old = p.get("repo_paths")
    if not p.get("manual"):
        p["urls"], p["cover_url"], p["repo_paths"] = upload_all(files, cover)
        cleanup(old, keep=p["repo_paths"])
    p["template"] = template
    db.set_template(p["row"], template)
    save_pending(key, p)
    send_review(key, acc, p, files, note=f"🎨 style → {template}")

def change_music(key, acc, mood):
    p = load_pending(key)
    if not p or p["format"] != "reel":
        notify.send(f"[{acc['name']}] no reel pending."); return
    stamp = new_stamp()
    config.VIDEOS.mkdir(exist_ok=True)
    if (p.get("pack") or {}).get("kind") == "math":
        return _music_math(key, acc, p, mood, stamp)
    src = config.VIDEOS / f"{key}-{stamp}-src.mp4"
    if p.get("manual") or not p["urls"]:
        notify.send(f"[{acc['name']}] manual-audio reel: music badalne ke liye pehle 'New topic' ya naya /reel banao."); return
    hosting.download(p["urls"][0], src)
    track, name = resolve_music(mood, acc["types"].get(p["type"], {}).get("music_mood", "auto"))
    out = video_gen.remux(src, track, config.VIDEOS / f"{key}-{stamp}.mp4")
    old = p["repo_paths"]
    manual = mood == "manual"
    p["manual"] = manual
    p["music"], p["music_name"], p["music_file"] = mood, name, str(track.relative_to(config.ROOT)) if track else ""
    if manual:
        p["urls"], p["cover_url"], p["repo_paths"] = [], None, []
    else:
        cover = out.with_suffix(".jpg")
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.4", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(cover)], check=True)
        p["urls"], p["cover_url"], p["repo_paths"] = upload_all([out], cover)
    cleanup(old, keep=p["repo_paths"])
    save_pending(key, p)
    send_review(key, acc, p, [out], note=f"🎵 music → {name}")

def _music_math(key, acc, p, mood, stamp):
    """Maths reel: voice+sfx stem + new music (ducked), video stream copied."""
    stem, src = config.VIDEOS / f"{key}-{stamp}-stem.m4a", config.VIDEOS / f"{key}-{stamp}-src.mp4"
    hosting.download_repo(p["stem_path"], stem); hosting.download_repo(p["video_path"], src)
    track, name = resolve_music(mood, acc["types"].get(p["type"], {}).get("music_mood", "auto"))
    out = vpipeline.remix(stem, track, src, config.VIDEOS / f"{key}-{stamp}.mp4", p["pack"]["duration"])
    import subprocess
    cover = out.with_suffix(".jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.3", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(cover)], check=True)
    old = [p["video_path"]] + ([p["repo_paths"][1]] if len(p["repo_paths"]) > 2 else [])
    p["urls"], p["cover_url"], new_paths = upload_all([out], cover)
    p["video_path"], p["repo_paths"] = new_paths[0], new_paths + [p["stem_path"]]
    p["manual"] = mood == "manual"
    p["music"], p["music_name"], p["music_file"] = mood, name, str(track.relative_to(config.ROOT)) if track else ""
    cleanup(old, keep=p["repo_paths"])
    save_pending(key, p)
    send_review(key, acc, p, [out], note=f"🎵 music → {name}")
