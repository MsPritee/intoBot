"""Where topics come from: 'news' (trending feeds) or 'evergreen' (your topic list, Gemini suggestions, or a topic you type)."""
import random, re
import config, db, rank, sources, gemini_gen
from vstudio import mathengine

def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]

def pick_news(key, acc, tcfg):
    ranked = rank.rank(sources.gather(tcfg), db.keyword_weights(key))
    for t in ranked[:60]:
        if len(t["title"].split()) < 5 or len(t["summary"]) < tcfg.get("min_summary_chars", 60):
            continue                                   # too vague: Gemini would have to guess
        if not rank.matches(t["text"], tcfg.get("include"), tcfg.get("exclude")):
            continue
        if db.is_duplicate(key, t["title"], t["url"], t["fingerprint"]):
            continue
        return t
    return None

def _topic(title, evergreen=True):
    return dict(title=title, url="topic:" + _slug(title), summary="", source="", sources=[], fingerprint=rank.fingerprint(title),
                text=title, evergreen=evergreen)

def pick_evergreen(key, acc, tcfg, custom=None):
    if custom:                                         # you typed it yourself: no duplicate check
        return _topic(" ".join(custom.split())[:120])
    path = config.ROOT / tcfg["topics_file"] if tcfg.get("topics_file") else None
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            title = line.strip()
            if title and not title.startswith("#"):
                t = _topic(title)
                if not db.is_duplicate(key, t["title"], t["url"], t["fingerprint"]):
                    return t
    for _ in range(3):                                 # list used up (or none): ask Gemini for a fresh one
        t = _topic(gemini_gen.suggest_topic(acc, tcfg, db.recent_titles(key, tcfg["type"])))
        if not db.is_duplicate(key, t["title"], t["url"], t["fingerprint"]):
            return t
    return None

def pick_math(key, acc, tcfg):
    """A fresh set of examples (pairs never used by this channel before) for the base-10 multiplication trick."""
    used = set()
    for fp in db.fingerprints(key, tcfg["type"]):
        used |= mathengine.pairs_in(fp)
    seed = random.randrange(10 ** 9)
    plan = mathengine.plan_examples(random.Random(seed), used)
    title = "Base-10 multiplication trick: " + ", ".join(f"{plan[k]['a']}×{plan[k]['b']}" for k in ("ex1", "ex3", "ex4"))
    pairs = " ".join(f"{plan[k]['a']}x{plan[k]['b']}" for k in ("ex1", "ex2", "ex3", "ex4", "cta"))
    return dict(title=title, url=f"math:{seed}", summary="", source="", sources=[], fingerprint="mul10 " + pairs, text=title,
                evergreen=True, math=dict(plan=plan, seed=seed))

def pick(key, acc, type_key, custom=None):
    tcfg = config.type_cfg(acc, type_key)
    if tcfg["engine"] == "math":
        return pick_math(key, acc, tcfg), tcfg
    if tcfg["engine"] == "evergreen":
        return pick_evergreen(key, acc, tcfg, custom), tcfg
    if custom:
        return pick_evergreen(key, acc, {**tcfg, "engine": "evergreen"}, custom), tcfg
    return pick_news(key, acc, tcfg), tcfg
