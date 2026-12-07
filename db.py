"""Phase 2: SQLite history, duplicate checks, and performance tracking."""
import sqlite3, time
from difflib import SequenceMatcher
from config import DB_PATH

def conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS posts(
        id INTEGER PRIMARY KEY, title TEXT, url TEXT, fingerprint TEXT, posted_at TEXT,
        status TEXT DEFAULT 'posted', ig_media_id TEXT,
        reach INTEGER, likes INTEGER, comments INTEGER, saves INTEGER, shares INTEGER, metrics_at TEXT)""")
    return c

def is_duplicate(title, url, fp, days=90, title_threshold=0.72, kw_threshold=0.5):
    c = conn()
    rows = c.execute("SELECT title,url,fingerprint FROM posts WHERE posted_at >= date('now', ?)",
                     (f"-{days} day",)).fetchall()
    fpset = set(fp.split())
    for r in rows:
        if url and r["url"] == url:
            return True
        if SequenceMatcher(None, title.lower(), r["title"].lower()).ratio() >= title_threshold:
            return True
        other = set((r["fingerprint"] or "").split())
        if fpset and other and len(fpset & other) / len(fpset | other) >= kw_threshold:
            return True
    return False

def add(title, url, fp, status="posted", media_id=None):
    c = conn()
    cur = c.execute("INSERT INTO posts(title,url,fingerprint,posted_at,status,ig_media_id) "
                    "VALUES(?,?,?,date('now'),?,?)", (title, url, fp, status, media_id))
    c.commit()
    return cur.lastrowid

def mark_posted(row_id, media_id):
    c = conn()
    c.execute("UPDATE posts SET status='posted', ig_media_id=?, posted_at=date('now') WHERE id=?", (media_id, row_id))
    c.commit()

def delete(row_id):
    c = conn(); c.execute("DELETE FROM posts WHERE id=?", (row_id,)); c.commit()

def needs_metrics(hours=24):
    c = conn()
    return c.execute("""SELECT id, ig_media_id FROM posts WHERE status='posted' AND ig_media_id IS NOT NULL
        AND metrics_at IS NULL AND posted_at <= date('now', ?)""", (f"-{max(1, hours // 24)} day",)).fetchall()

def save_metrics(row_id, m):
    c = conn()
    c.execute("UPDATE posts SET reach=?,likes=?,comments=?,saves=?,shares=?,metrics_at=? WHERE id=?",
              (m.get("reach", 0), m.get("likes", 0), m.get("comments", 0), m.get("saved", 0),
               m.get("shares", 0), time.strftime("%Y-%m-%d"), row_id))
    c.commit()

def keyword_weights(max_bonus=5.0):
    """Keywords from posts with above-average reach get a score bonus in ranking."""
    c = conn()
    rows = c.execute("SELECT fingerprint, reach FROM posts WHERE reach IS NOT NULL").fetchall()
    if len(rows) < 5:
        return {}
    avg = sum(r["reach"] for r in rows) / len(rows)
    acc = {}
    for r in rows:
        for k in (r["fingerprint"] or "").split():
            acc.setdefault(k, []).append(r["reach"])
    return {k: max_bonus * min(1, (sum(v) / len(v) - avg) / avg) for k, v in acc.items()
            if sum(v) / len(v) > avg}
