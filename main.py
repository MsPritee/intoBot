"""Usage: python main.py [run|approve|discard|insights|dry-run]"""
import json, sys, time, traceback
import config, db, sources, rank, gemini_gen, image_gen, publish, notify

def pick_topic():
    ranked = rank.rank(sources.gather(), db.keyword_weights())
    for t in ranked[:40]:
        if not db.is_duplicate(t["title"], t["url"], t["fingerprint"]):
            return t
    return None

def run(dry=False):
    if config.PENDING_PATH.exists() and not dry:
        notify.send("⏸ Previous post still awaiting approval - skipping today's run.")
        return
    topic = pick_topic()
    if not topic:
        notify.send("No fresh topic found today."); return
    print(f"[topic] {topic['title']}  (seen in: {', '.join(topic['sources'])})")
    content = gemini_gen.generate(topic)
    img = image_gen.render(content["image_title"], content["bullets"], topic["source"],
                           config.IMAGES / f"{time.strftime('%Y%m%d-%H%M')}.jpg")
    print(f"[image] {img}\n[caption]\n{content['caption']}")
    if dry:
        return
    url = publish.upload_to_github(img)
    row = db.add(topic["title"], topic["url"], topic["fingerprint"],
                 status="pending" if config.APPROVAL_MODE else "posting")
    if config.APPROVAL_MODE:
        config.PENDING_PATH.write_text(json.dumps(dict(row=row, image_url=url, caption=content["caption"])))
        notify.send_photo(img, f"Review me:\n\n{content['caption']}")
        notify.send("Approve → run workflow with action 'approve'. Reject → 'discard'.")
    else:
        media_id = publish.publish(url, content["caption"])
        db.mark_posted(row, media_id)
        notify.send(f"Posted ✅ {topic['title']}")

def approve():
    p = json.loads(config.PENDING_PATH.read_text())
    media_id = publish.publish(p["image_url"], p["caption"])
    db.mark_posted(p["row"], media_id)
    config.PENDING_PATH.unlink()
    notify.send("Posted ✅ (approved)")

def discard():
    p = json.loads(config.PENDING_PATH.read_text())
    db.delete(p["row"]); config.PENDING_PATH.unlink()
    notify.send("Pending post discarded 🗑")

def collect_insights():
    for r in db.needs_metrics():
        try:
            db.save_metrics(r["id"], publish.insights(r["ig_media_id"]))
        except Exception as e:
            print(f"[insights] {r['ig_media_id']}: {e}")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    try:
        {"run": run, "approve": approve, "discard": discard, "insights": collect_insights,
         "dry-run": lambda: run(dry=True)}[cmd]()
    except Exception as e:
        traceback.print_exc()
        notify.send(f"❌ Bot failed ({cmd}): {e}")
        sys.exit(1)
