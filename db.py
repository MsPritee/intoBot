"""SQLite history (per account), duplicate checks, schedule slots, performance tracking and reports."""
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
        account TEXT DEFAULT '', category TEXT DEFAULT '', kind TEXT DEFAULT 'image',
        ctype TEXT DEFAULT '', template TEXT DEFAULT '')""")
    cols = {r["name"] for r in c.execute("PRAGMA table_info(posts)")}
    for col, ddl in (("account", "TEXT DEFAULT ''"), ("category", "TEXT DEFAULT ''"), ("kind", "TEXT DEFAULT 'image'"),
                     ("ctype", "TEXT DEFAULT ''"), ("template", "TEXT DEFAULT ''")):
        if col not in cols:                                   # upgrade older databases in place
            c.execute(f"ALTER TABLE posts ADD COLUMN {col} {ddl}")
    c.execute("""CREATE TABLE IF NOT EXISTS slot_runs(account TEXT, day TEXT, slot TEXT,
                 attempts INTEGER DEFAULT 0, done INTEGER DEFAULT 0, PRIMARY KEY(account, day, slot))""")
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

def recent_titles(account, ctype, n=40):
    return [r["title"] for r in conn().execute(
        "SELECT title FROM posts WHERE account=? AND ctype=? ORDER BY id DESC LIMIT ?", (account, ctype, n))]

def add(account, title, url, fp, status="posted", media_id=None, category="", kind="image", ctype="", template=""):
    c = conn()
    cur = c.execute("INSERT INTO posts(account,title,url,fingerprint,posted_at,status,ig_media_id,category,kind,ctype,template) "
                    "VALUES(?,?,?,?,date('now'),?,?,?,?,?,?)",
                    (account, title, url, fp, status, media_id, category, kind, ctype, template))
    c.commit()
    return cur.lastrowid

def set_template(row_id, template):
    c = conn(); c.execute("UPDATE posts SET template=? WHERE id=?", (template, row_id)); c.commit()

def mark_posted(row_id, media_id):
    c = conn()
    c.execute("UPDATE posts SET status='posted', ig_media_id=?, posted_at=date('now') WHERE id=?", (media_id, row_id))
    c.commit()

def reject(row_id):
    """Keep the row (so the topic is never picked again) but mark it as not posted."""
    c = conn(); c.execute("UPDATE posts SET status='rejected' WHERE id=?", (row_id,)); c.commit()

def delete(row_id):
    c = conn(); c.execute("DELETE FROM posts WHERE id=?", (row_id,)); c.commit()

# ---- schedule slots (one row per account/day/slot; attempts are capped so a broken slot can't spam you)
def slot_state(account, day, slot):
    r = conn().execute("SELECT attempts, done FROM slot_runs WHERE account=? AND day=? AND slot=?", (account, day, slot)).fetchone()
    return (r["attempts"], bool(r["done"])) if r else (0, False)

def slot_begin(account, day, slot):
    c = conn()
    c.execute("INSERT OR IGNORE INTO slot_runs(account,day,slot) VALUES(?,?,?)", (account, day, slot))
    c.execute("UPDATE slot_runs SET attempts=attempts+1 WHERE account=? AND day=? AND slot=?", (account, day, slot))
    c.commit()

def slot_done(account, day, slot):
    c = conn(); c.execute("UPDATE slot_runs SET done=1 WHERE account=? AND day=? AND slot=?", (account, day, slot)); c.commit()

# ---- stats
def summary(account):
    c = conn()
    n = c.execute("SELECT COUNT(*) n FROM posts WHERE status='posted' AND account=?", (account,)).fetchone()["n"]
    last = c.execute("SELECT MAX(posted_at) d FROM posts WHERE status='posted' AND account=?", (account,)).fetchone()["d"]
    return n, last

def next_series_no(account, category, ctype=None):
    """#N on the image: posts already made in this category (or content type), plus one."""
    col, val = ("ctype", ctype) if ctype else ("category", category)
    n = conn().execute(f"SELECT COUNT(*) n FROM posts WHERE account=? AND {col}=? AND status!='rejected'",
                       (account, val)).fetchone()["n"]
    return n + 1

def needs_metrics():
    return conn().execute("""SELECT id, ig_media_id, account FROM posts WHERE status='posted' AND ig_media_id IS NOT NULL
        AND ig_media_id!='manual' AND metrics_at IS NULL AND posted_at <= date('now', '-1 day')""").fetchall()

def save_metrics(row_id, m):
    c = conn()
    c.execute("UPDATE posts SET reach=?,likes=?,comments=?,saves=?,shares=?,metrics_at=? WHERE id=?",
              (m.get("reach", 0), m.get("likes", 0), m.get("comments", 0), m.get("saved", 0),
               m.get("shares", 0), time.strftime("%Y-%m-%d"), row_id))
    c.commit()

def report(days=30):
    return conn().execute("""SELECT account, ctype, kind, template, COUNT(*) n, AVG(reach) reach, AVG(likes) likes, AVG(saves) saves
        FROM posts WHERE status='posted' AND reach IS NOT NULL AND posted_at >= date('now', ?)
        GROUP BY account, ctype, kind ORDER BY reach DESC""", (f"-{days} day",)).fetchall()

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

def fingerprints(account, ctype):
    return [r["fingerprint"] or "" for r in conn().execute(
        "SELECT fingerprint FROM posts WHERE account=? AND ctype=? AND status!='rejected'", (account, ctype))]
