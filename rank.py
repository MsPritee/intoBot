"""Phase 1b: cluster similar headlines across sources and score them."""
import math, re

STOP = set("""the and for with that this from have has had are was were will would could should about into over after
before more most than then them they their there here what when where which while who whom why how can its it's you
your our out not but all any new says say said just now one two get gets got also been being via report reports
reportedly first latest users user app apps company launch launches launched announces announced""".split())

def keywords(title):
    toks = re.findall(r"[a-z0-9][a-z0-9+.\-]*", title.lower())
    seen, out = set(), []
    for t in toks:
        t = t.strip(".-")
        if len(t) > 2 and t not in STOP and t not in seen:
            seen.add(t); out.append(t)
    return out

def fingerprint(title):
    return " ".join(sorted(keywords(title)[:8]))

def _similar(a, b):
    shared = len(a & b)
    return shared >= 2 and shared / min(len(a), len(b)) >= 0.4

def rank(items, weights=None):
    """weights: optional {keyword: bonus} learned from past post performance."""
    weights = weights or {}
    clusters = []
    for it in items:
        kw = set(keywords(it["title"]))
        if len(kw) < 2:
            continue
        for c in clusters:
            if _similar(kw, c["kw"]):
                c["items"].append(it); c["kw"] |= kw
                break
        else:
            clusters.append(dict(kw=kw, items=[it]))
    ranked = []
    for c in clusters:
        sources = {i["source"] for i in c["items"]}
        engagement = sum(math.log10(1 + i["score"]) for i in c["items"])
        bonus = sum(weights.get(k, 0) for k in c["kw"])
        rep = max(c["items"], key=lambda i: (len(i["summary"]), -i["score"]))
        ranked.append(dict(title=rep["title"], url=rep["url"], summary=rep["summary"], source=rep["source"],
                           sources=sorted(sources), fingerprint=fingerprint(rep["title"]),
                           text=" ".join(i["title"] for i in c["items"]) + " " + rep["summary"],
                           score=10 * len(sources) + engagement + bonus))
    return sorted(ranked, key=lambda r: r["score"], reverse=True)


def matches(text, include=None, exclude=None):
    """Whole-word keyword filter used for per-account topics."""
    t = text.lower()
    hit = lambda k: re.search(r"(?<![a-z0-9])" + re.escape(k.lower()) + r"(?![a-z0-9])", t)
    if any(hit(k) for k in (exclude or [])):
        return False
    return not include or any(hit(k) for k in include)
