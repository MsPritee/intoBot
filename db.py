"""Phase 2: SQLite history (per account), duplicate checks, run log and performance tracking."""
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
        reach INTEGER, likes INTEGER, comments INTEGER, saves INTEGER, shares INTEGER, metrics_at TEXT,
        account TEXT DEFAULT '', category TEXT DEFAULT '', kind TEXT DEFAULT 'post')""")
    cols = {r["name"] for r in c.execute("PRAGMA table_info(posts)")}
    if "account" not in cols:                       # upgrade a single-account database
        c.execute("ALTER TABLE posts ADD COLUMN account TEXT DEFAULT ''")
    if "category" not in cols:
        c.execute("ALTER TABLE posts ADD COLUMN category TEXT DEFAULT ''")
    if "kind" not in cols:
        c.execute("ALTER TABLE posts ADD COLUMN kind TEXT DEFAULT 'post'")
    c.execute("CREATE TABLE IF NOT EXISTS runs(account TEXT, day TEXT, PRIMARY KEY(account, day))")
    c.commit()
    return c

def is_duplicate(account, title, url, fp, days=90, title_threshold=0.72, kw_threshold=0.5):
    rows = conn().execute("""SELECT title,url,fingerprint FROM posts
        WHERE posted_at >= date('now', ?) AND (account=? OR account='' OR account IS NULL)""",
                          (f"-{days} day", account)).fetchall()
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

def add(account, title, url, fp, status="posted", media_id=None, category="", kind="post"):
    c = conn()
    cur = c.execute("INSERT INTO posts(account,title,url,fingerprint,posted_at,status,ig_media_id,category,kind) "
                    "VALUES(?,?,?,?,date('now'),?,?,?,?)", (account, title, url, fp, status, media_id, category, kind))
    c.commit()
    return cur.lastrowid

def mark_posted(row_id, media_id):
    c = conn()
    c.execute("UPDATE posts SET status='posted', ig_media_id=?, posted_at=date('now') WHERE id=?", (media_id, row_id))
    c.commit()

def reject(row_id):
    """Keep the row (so the topic is never picked again) but mark it as not posted."""
    c = conn(); c.execute("UPDATE posts SET status='rejected' WHERE id=?", (row_id,)); c.commit()

def delete(row_id):
    c = conn(); c.execute("DELETE FROM posts WHERE id=?", (row_id,)); c.commit()

def has_run_today(account):
    return conn().execute("SELECT 1 FROM runs WHERE account=? AND day=date('now')", (account,)).fetchone() is not None

def mark_run(account):
    c = conn(); c.execute("INSERT OR IGNORE INTO runs VALUES(?, date('now'))", (account,)); c.commit()

def summary(account):
    c = conn()
    n = c.execute("SELECT COUNT(*) n FROM posts WHERE status='posted' AND account=?", (account,)).fetchone()["n"]
    last = c.execute("SELECT MAX(posted_at) d FROM posts WHERE status='posted' AND account=?", (account,)).fetchone()["d"]
    return n, last

def needs_metrics():
    return conn().execute("""SELECT id, ig_media_id, account FROM posts WHERE status='posted' AND ig_media_id IS NOT NULL
        AND metrics_at IS NULL AND posted_at <= date('now', '-1 day')""").fetchall()

def save_metrics(row_id, m):
    c = conn()
    c.execute("UPDATE posts SET reach=?,likes=?,comments=?,saves=?,shares=?,metrics_at=? WHERE id=?",
              (m.get("reach", 0), m.get("likes", 0), m.get("comments", 0), m.get("saved", 0),
               m.get("shares", 0), time.strftime("%Y-%m-%d"), row_id))
    c.commit()

def keyword_weights(account, max_bonus=5.0):
    """Keywords from this account's above-average-reach posts get a ranking bonus."""
    rows = conn().execute("SELECT fingerprint, reach FROM posts WHERE reach IS NOT NULL AND account=?", (account,)).fetchall()
    if len(rows) < 5:
        return {}
    avg = sum(r["reach"] for r in rows) / len(rows)
    acc = {}
    for r in rows:
        for k in (r["fingerprint"] or "").split():
            acc.setdefault(k, []).append(r["reach"])
    return {k: max_bonus * min(1, (sum(v) / len(v) - avg) / max(avg, 1)) for k, v in acc.items() if sum(v) / len(v) > avg}

def next_series_no(account, category):
    """#N shown on the image: how many posts this account already has in this category, plus one."""
    n = conn().execute("SELECT COUNT(*) n FROM posts WHERE account=? AND category=? AND status!='rejected'",
                       (account, category)).fetchone()["n"]
    return n + 1
