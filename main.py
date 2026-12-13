"""Usage: python main.py <command> [account|all|auto]
posts : due | run | approve | discard | next | dry-run
reels : reel-make | reel-approve | reel-discard | reel-next | reel-dry-run
other : status | templates | insights"""
import json, sys, time, traceback
import config, db, sources, rank, gemini_gen, image_gen, publish, notify, categories, hosting, video_gen

def pending_path(key):
    return config.DATA / f"pending_{key}.json"

def pick_topic(key, acc):
    ranked = rank.rank(sources.gather(acc), db.keyword_weights(key))
    min_summary = acc.get("min_summary_chars", 60)
    for t in ranked[:60]:
        if len(t["title"].split()) < 5 or len(t["summary"]) < min_summary:
            continue                                   # too vague: Gemini would have to guess
        if not rank.matches(t["text"], acc.get("include"), acc.get("exclude")):
            continue
        if db.is_duplicate(key, t["title"], t["url"], t["fingerprint"]):
            continue
        return t
    return None

def logo_for(key):
    p = config.ROOT / "assets" / f"logo_{key}.png"
    return p if p.exists() else config.ROOT / "assets" / "logo.png"

def run_account(key, acc, dry=False):
    """Returns True when the run finished (post queued/published, or no topic)."""
    name = acc["name"]
    if pending_path(key).exists() and not dry:
        notify.send(f"⏸ [{name}] previous post is still waiting for approval - skipped.")
        return True
    topic = pick_topic(key, acc)
    if not topic:
        notify.send(f"[{name}] No fresh matching topic found." if not dry else "no topic")
        return True
    print(f"[{key}] topic: {topic['title']}  (seen in: {', '.join(topic['sources'])})")
    content = gemini_gen.generate(topic, acc)
    cat_key = categories.classify(topic, acc)
    cat = categories.get(cat_key)
    series_no = db.next_series_no(key, cat_key) if cat["numbered"] else None
    img = image_gen.render(content["image_title"], content["bullets"], topic["source"],
                           config.IMAGES / f"{key}-{time.strftime('%Y%m%d-%H%M')}.jpg",
                           name=name, handle=acc["handle"], category=cat, series_no=series_no,
                           cta=acc.get("cta"), logo=logo_for(key))
    print(f"[{key}] category: {cat_key} #{series_no} (template {cat['template']})\n{content['caption']}")
    if dry:
        return True
    url = publish.upload_to_github(img)
    approval = acc.get("approval", config.APPROVAL_MODE)
    row = db.add(key, topic["title"], topic["url"], topic["fingerprint"],
                 status="pending" if approval else "posting", category=cat_key)
    if approval:
        pending_path(key).write_text(json.dumps(dict(row=row, title=topic["title"], image_url=url,
                                                     caption=content["caption"])))
        notify.send_photo(img, f"👀 [{name}] {acc['handle']}\n🏷 {cat['label']}" + (f" #{series_no}" if series_no else "") + f"\n{topic['title']}",
                          buttons=[[("✅ Approve", f"approve:{key}"), ("🔄 Another topic", f"next:{key}")],
                                   [("🗑 Discard", f"discard:{key}")]])
        notify.send(f"Caption for [{name}]:\n\n{content['caption']}")
    else:
        uid, tok = config.creds(acc)
        db.mark_posted(row, publish.publish(uid, tok, url, content["caption"]))
        notify.send(f"Posted ✅ [{name}] {topic['title']}")
    return True

def approve(key, acc):
    pp = pending_path(key)
    if not pp.exists():
        notify.send(f"[{acc['name']}] nothing pending."); return
    p = json.loads(pp.read_text())
    uid, tok = config.creds(acc)
    media_id = publish.publish(uid, tok, p["image_url"], p["caption"])   # if this fails, pending stays for retry
    db.mark_posted(p["row"], media_id)
    pp.unlink()
    notify.send(f"Posted ✅ [{acc['name']}] {p.get('title', '')}")

def discard(key, acc):
    pp = pending_path(key)
    if not pp.exists():
        notify.send(f"[{acc['name']}] nothing pending."); return
    db.delete(json.loads(pp.read_text())["row"]); pp.unlink()
    notify.send(f"🗑 [{acc['name']}] pending post discarded.")

def next_topic(key, acc):
    pp = pending_path(key)
    if pp.exists():
        db.reject(json.loads(pp.read_text())["row"]); pp.unlink()   # rejected topic is never reused
    run_account(key, acc)

def preview_templates(accounts, arg):
    """Render one sample per category with the account's name/handle and send them to Telegram."""
    key = arg if arg in accounts else next((k for k, a in accounts.items() if a["enabled"]), next(iter(accounts)))
    acc, cfg = accounts[key], categories.load()
    for ck in (acc.get("categories") or list(cfg["categories"])):
        if ck not in cfg["categories"]:
            continue
        cat, s = categories.get(ck, cfg), cfg["categories"][ck]
        img = image_gen.render(s["sample"]["title"], s["sample"]["bullets"], "Sample Source",
                               config.IMAGES / "previews" / f"{key}-{ck}.jpg", name=acc["name"], handle=acc["handle"],
                               category=cat, series_no=12, cta=acc.get("cta"), logo=logo_for(key))
        kws = ", ".join(s.get("keywords", [])[:6]) or "everything else (default)"
        notify.send_photo(img, f"🎨 {cat['label']} · template '{cat['template']}'\nUsed when topic has: {kws}")
        print(f"[templates] {img}")

def status(accounts):
    lines = ["📊 Bot status"]
    for key, acc in accounts.items():
        n, last = db.summary(key)
        lines.append(f"{'🟢' if acc['enabled'] else '⚪'} {key} ({acc['name']}) {acc['handle']}\n"
                     f"   pending post: {'YES' if pending_path(key).exists() else 'no'} | pending reel: {'YES' if reel_pending_path(key).exists() else 'no'}"
                     f" | posted: {n} | last: {last or '-'}")
    notify.send("\n".join(lines)); print("\n".join(lines))

def collect_insights(accounts):
    for r in db.needs_metrics():
        acc = accounts.get(r["account"]) or next(iter(accounts.values()))
        try:
            db.save_metrics(r["id"], publish.insights(config.creds(acc)[1], r["ig_media_id"]))
        except Exception as e:
            print(f"[insights] {r['ig_media_id']}: {e}")

def resolve(arg, accounts, only_pending=False, pending_fn=None):
    """'all' -> every enabled account; 'auto'/'' -> the only pending account; else a named account."""
    arg = (arg or "auto").lower()
    pending_fn = pending_fn or pending_path
    if arg == "all":
        keys = [k for k, a in accounts.items() if a["enabled"]]
        return [k for k in keys if pending_fn(k).exists()] if only_pending else keys
    if arg == "auto":
        pend = [k for k in accounts if pending_fn(k).exists()]
        if len(pend) == 1: return pend
        notify.send("Which account? Pending: " + (", ".join(pend) or "none") + "\nUse e.g. /approve " + (pend[0] if pend else "tech"))
        return []
    if arg not in accounts:
        notify.send(f"Unknown account '{arg}'. Available: {', '.join(accounts)}"); return []
    return [arg]


# ---------------------------------------------------------------- reels
def reel_pending_path(key):
    return config.DATA / f"reelpending_{key}.json"

def _reel_cleanup(p):
    for rp in p.get("repo_paths", []):
        hosting.delete(rp)

def make_reel(key, acc, dry=False):
    """Gemini script -> HTML/CSS scenes -> Puppeteer frames -> FFmpeg MP4 -> Telegram review."""
    name = acc["name"]
    if reel_pending_path(key).exists() and not dry:
        notify.send(f"⏸ [{name}] previous reel is still waiting for review - skipped.")
        return True
    topic = pick_topic(key, acc)
    if not topic:
        notify.send(f"[{name}] No fresh matching topic for a reel."); return True
    print(f"[{key}] reel topic: {topic['title']}")
    content = gemini_gen.generate_reel(topic, acc)
    cat_key = categories.classify(topic, acc)
    cat = categories.get(cat_key)
    series_no = db.next_series_no(key, cat_key) if cat["numbered"] else None
    mp4, cover = video_gen.render(content, topic, acc, cat, series_no,
                                  config.VIDEOS / f"{key}-{time.strftime('%Y%m%d-%H%M')}.mp4", logo=logo_for(key))
    label = cat["label"] + (f" #{series_no}" if series_no else "")
    print(f"[{key}] reel: {mp4} ({mp4.stat().st_size // 1024} KB) | {label}\n{content['caption']}")
    if dry:
        notify.send_video(mp4, f"🧪 DRY RUN [{name}] {label}\n{topic['title']}")
        notify.send(f"Caption (Gemini):\n\n{content['caption']}")
        return True
    video_url, vpath = hosting.upload(mp4)
    cover_url, cpath = hosting.upload(cover)
    review = acc.get("reel_approval", True)             # testing phase: every reel is reviewed by you first
    row = db.add(key, topic["title"], topic["url"], topic["fingerprint"],
                 status="pending" if review else "posting", category=cat_key, kind="reel")
    p = dict(row=row, title=topic["title"], video_url=video_url, cover_url=cover_url,
             repo_paths=[vpath, cpath], caption=content["caption"])
    if review:
        reel_pending_path(key).write_text(json.dumps(p))
        notify.send_video(mp4, f"🎬 [{name}] {acc['handle']}\n🏷 {label}\n{topic['title']}",
                          buttons=[[("✅ Upload to Instagram", f"vapprove:{key}"), ("🔄 Another topic", f"vnext:{key}")],
                                   [("🗑 Discard", f"vdiscard:{key}")]])
        notify.send(f"Caption for [{name}] reel:\n\n{content['caption']}")
    else:
        uid, tok = config.creds(acc)
        db.mark_posted(row, publish.publish_reel(uid, tok, video_url, content["caption"], cover_url))
        _reel_cleanup(p)
        notify.send(f"Reel posted ✅ [{name}] {topic['title']}")
    return True

def reel_approve(key, acc):
    pp = reel_pending_path(key)
    if not pp.exists():
        notify.send(f"[{acc['name']}] no reel pending."); return
    p = json.loads(pp.read_text())
    uid, tok = config.creds(acc)
    media_id = publish.publish_reel(uid, tok, p["video_url"], p["caption"], p.get("cover_url"))  # failure keeps it pending
    db.mark_posted(p["row"], media_id)
    _reel_cleanup(p); pp.unlink()
    notify.send(f"Reel posted ✅ [{acc['name']}] {p.get('title', '')}")

def reel_discard(key, acc):
    pp = reel_pending_path(key)
    if not pp.exists():
        notify.send(f"[{acc['name']}] no reel pending."); return
    p = json.loads(pp.read_text())
    db.delete(p["row"]); _reel_cleanup(p); pp.unlink()
    notify.send(f"🗑 [{acc['name']}] pending reel discarded.")

def reel_next(key, acc):
    pp = reel_pending_path(key)
    if pp.exists():
        p = json.loads(pp.read_text())
        db.reject(p["row"]); _reel_cleanup(p); pp.unlink()     # rejected topic is never reused
    make_reel(key, acc)

REEL_CMDS = {"reel-make": make_reel, "reel-approve": reel_approve, "reel-discard": reel_discard, "reel-next": reel_next}

def migrate_legacy(accounts):
    old = config.DATA / "pending.json"          # single-account version of the bot
    if old.exists():
        old.rename(pending_path(next(iter(accounts))))

def main(cmd, arg):
    accounts = config.load_accounts()
    migrate_legacy(accounts)
    failed = False
    if cmd == "status":
        return status(accounts)
    if cmd == "templates":
        return preview_templates(accounts, arg)
    if cmd == "insights":
        return collect_insights(accounts)
    if cmd == "due":
        hour = time.gmtime().tm_hour
        keys = [k for k, a in accounts.items() if a["enabled"] and hour >= a.get("post_hour_utc", 3) and not db.has_run_today(k)]
    elif cmd in REEL_CMDS or cmd == "reel-dry-run":
        if cmd in ("reel-make", "reel-dry-run"):
            keys = resolve("all" if (arg or "auto") == "auto" else arg, accounts)
        else:
            keys = resolve(arg, accounts, only_pending=cmd != "reel-next", pending_fn=reel_pending_path)
    elif cmd in ("approve", "discard", "next"):
        keys = resolve(arg, accounts, only_pending=cmd != "next")
    else:                                       # run, dry-run
        keys = resolve("all" if (arg or "auto") == "auto" else arg, accounts)
    for key in keys:
        acc = accounts[key]
        try:
            if cmd == "reel-dry-run":
                make_reel(key, acc, dry=True)
            elif cmd in REEL_CMDS:
                REEL_CMDS[cmd](key, acc)
            elif cmd in ("due", "run", "dry-run"):
                if run_account(key, acc, dry=cmd == "dry-run") and cmd == "due":
                    db.mark_run(key)
            else:
                {"approve": approve, "discard": discard, "next": next_topic}[cmd](key, acc)
        except Exception as e:
            failed = True
            traceback.print_exc()
            notify.send(f"❌ [{acc['name']}] {cmd} failed: {e}")
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "status", sys.argv[2] if len(sys.argv) > 2 else "")
