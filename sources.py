"""Phase 1: gather headlines from free sources. Every fetcher fails soft."""
import html, re, requests, feedparser

UA = {"User-Agent": "Mozilla/5.0 (compatible; TechTrendBot/1.0)"}

RSS_FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Gadgets360": "https://www.gadgets360.com/rss/news",
}
SUBREDDITS = ["technology", "gadgets"]

def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()

def fetch_rss(limit=15):
    items = []
    for name, url in RSS_FEEDS.items():
        try:
            feed = feedparser.parse(url, request_headers=UA)
            for e in feed.entries[:limit]:
                items.append(dict(title=clean(e.get("title")), url=e.get("link", ""),
                                  summary=clean(e.get("summary"))[:800], source=name, score=0))
        except Exception as ex:
            print(f"[rss] {name} failed: {ex}")
    return items

def fetch_hn(limit=30):
    items = []
    try:
        ids = requests.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=15).json()[:limit]
        for i in ids:
            d = requests.get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=15).json()
            if d and d.get("url") and d.get("title"):
                items.append(dict(title=d["title"], url=d["url"], summary="",
                                  source="Hacker News", score=d.get("score", 0)))
    except Exception as ex:
        print(f"[hn] failed: {ex}")
    return items

def fetch_reddit(limit=20):
    items = []
    for sub in SUBREDDITS:
        try:
            r = requests.get(f"https://www.reddit.com/r/{sub}/top.json?t=day&limit={limit}",
                             headers=UA, timeout=15)
            r.raise_for_status()  # Reddit often returns 403 to cloud IPs; that's OK, we skip it
            for c in r.json()["data"]["children"]:
                d = c["data"]
                if d.get("stickied"):
                    continue
                items.append(dict(title=d["title"], url=d.get("url", ""), summary=clean(d.get("selftext"))[:500],
                                  source=f"r/{sub}", score=d.get("score", 0)))
        except Exception as ex:
            print(f"[reddit] r/{sub} failed: {ex}")
    return items

def gather():
    items = fetch_rss() + fetch_hn() + fetch_reddit()
    print(f"[sources] {len(items)} headlines gathered")
    return items
