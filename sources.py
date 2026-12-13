"""Phase 1: gather headlines from free sources. Every fetcher fails soft; results are cached per run."""
import html, re, requests, feedparser

UA = {"User-Agent": "Mozilla/5.0 (compatible; TechTrendBot/1.0)"}
RSS_FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Gadgets360": "https://www.gadgets360.com/rss/news",
}
SUBREDDITS = ["technology", "gadgets"]
_cache = {}

def _cached(key, fn):
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]

def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()

def _feed(name, url, limit):
    try:
        feed = feedparser.parse(url, request_headers=UA)
        return [dict(title=clean(e.get("title")), url=e.get("link", ""), summary=clean(e.get("summary"))[:800],
                     source=name, score=0) for e in feed.entries[:limit]]
    except Exception as ex:
        print(f"[rss] {name} failed: {ex}")
        return []

def _hn(limit):
    items = []
    try:
        ids = requests.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=15).json()[:limit]
        for i in ids:
            d = requests.get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=15).json()
            if d and d.get("url") and d.get("title"):
                items.append(dict(title=d["title"], url=d["url"], summary="", source="Hacker News", score=d.get("score", 0)))
    except Exception as ex:
        print(f"[hn] failed: {ex}")
    return items

def _reddit(sub, limit):
    try:
        r = requests.get(f"https://www.reddit.com/r/{sub}/top.json?t=day&limit={limit}", headers=UA, timeout=15)
        r.raise_for_status()   # Reddit blocks many cloud IPs (403); we just skip it
        return [dict(title=c["data"]["title"], url=c["data"].get("url", ""), summary=clean(c["data"].get("selftext"))[:500],
                     source=f"r/{sub}", score=c["data"].get("score", 0))
                for c in r.json()["data"]["children"] if not c["data"].get("stickied")]
    except Exception as ex:
        print(f"[reddit] r/{sub} failed: {ex}")
        return []

def gather(acc=None):
    """acc may override: feeds {name: url}, hn (bool), subreddits [..]."""
    acc = acc or {}
    items = []
    for name, url in (acc.get("feeds") or RSS_FEEDS).items():
        items += _cached(("rss", url), lambda n=name, u=url: _feed(n, u, 15))
    if acc.get("hn", True):
        items += _cached(("hn",), lambda: _hn(30))
    for sub in acc.get("subreddits", SUBREDDITS):
        items += _cached(("reddit", sub), lambda s=sub: _reddit(s, 20))
    print(f"[sources] {len(items)} headlines gathered")
    return items
