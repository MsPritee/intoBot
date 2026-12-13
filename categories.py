"""Topic -> category (series). Each category has a fixed template, colours, icon and label,
so followers recognise the post type at a glance."""
import json, re
from config import ROOT

def load():
    return json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))

def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def _hit(kw, text):
    return re.search(r"(?<![a-z0-9])" + re.escape(kw.lower()) + r"(?![a-z0-9])", text) is not None

def classify(topic, acc, cfg=None):
    """Keyword score: title hit = 2, summary hit = 1, times the category weight. Falls back to the account default."""
    cfg = cfg or load()
    cats = cfg["categories"]
    title, text = topic["title"].lower(), topic.get("text", topic["title"]).lower()
    best, best_score = None, 0
    for key in (acc.get("categories") or list(cats)):
        c = cats.get(key)
        if not c:
            continue
        score = sum(2 if _hit(k, title) else 1 if _hit(k, text) else 0 for k in c.get("keywords", []))
        score *= c.get("weight", 1)
        if score > best_score:
            best, best_score = key, score
    fallback = acc.get("default_category", "general")
    return best or (fallback if fallback in cats else "general")

def get(key, cfg=None):
    cfg = cfg or load()
    c = cfg["categories"].get(key) or cfg["categories"]["general"]
    col = c["colors"]
    return dict(key=key, label=c["label"], template=c.get("template", "headline"), icon=c.get("icon", "spark"),
                c1=_rgb(col["bg1"]), c2=_rgb(col["bg2"]), accent=_rgb(col["accent"]),
                numbered=cfg.get("numbered", True), video=c.get("video", "focus"))
