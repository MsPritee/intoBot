"""Phase 3: Gemini writes the post / reel script / captions in original words (model rotation + retries, strict JSON)."""
import json, re, time, requests
from config import GEMINI_API_KEY

API = "https://generativelanguage.googleapis.com/v1beta"
HDR = {"x-goog-api-key": GEMINI_API_KEY}
TEXT_MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
RETRYABLE = (429, 500, 502, 503, 504)

HEAD = """You write for the Instagram page "{name}" ({niche}). Audience: curious Indian readers.
Write in: {language}.
Rewrite the news below COMPLETELY in your own simple words. Never copy sentences from the source.
Do not invent facts beyond what the headline and summary support.

Headline: {title}
Summary: {summary}
Source: {source}

"""
POST_PROMPT = HEAD + """Return ONLY JSON with exactly these keys:
{{
  "image_title": "punchy headline for the image, MAX 7 words",
  "bullets": ["3 short bullets, each under 14 words, simple language"],
  "caption": "Line 1: a hook. Then a 2-line plain explanation. Then a call to action (follow/save/share/comment question).",
  "hashtags": ["5 to 8 relevant hashtags, each starting with #"]
}}"""
REEL_PROMPT = HEAD + """This is a 15-second Instagram Reel script (text on screen, no voice). Return ONLY JSON with exactly these keys:
{{
  "hook": "scroll-stopping opening line, MAX 8 words",
  "points": ["3 points (4 only if really needed), each MAX 12 words, one idea each, simple words"],
  "outro": "one short call-to-action line for the last screen, MAX 8 words",
  "caption": "Line 1: a hook. Then a 2-line plain explanation. Then a call to action (follow/save/share/comment question).",
  "hashtags": ["5 to 8 relevant hashtags, each starting with #"]
}}"""

def _ask(prompt, rounds=3):
    """Send the prompt to Gemini, rotating models on 404/5xx/timeouts; returns the parsed JSON dict."""
    last_err = None
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8, "maxOutputTokens": 2048}}
    for rnd in range(rounds):
        for model in TEXT_MODELS:
            try:
                r = requests.post(f"{API}/models/{model}:generateContent", json=body, headers=HDR, timeout=(10, 45))
            except (requests.Timeout, requests.ConnectionError) as e:
                print(f"[gemini] {model}: {type(e).__name__}, trying next"); last_err = f"{model}: {type(e).__name__}"; continue
            if r.status_code == 404:
                print(f"[gemini] {model}: not found, skipping"); continue
            if r.status_code in RETRYABLE:
                print(f"[gemini] {model}: HTTP {r.status_code}, trying next"); last_err = f"{model}: HTTP {r.status_code}"; continue
            r.raise_for_status()
            try:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                data = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip()).strip())
                print(f"[gemini] OK with {model}")
                return data
            except (KeyError, IndexError, ValueError) as e:
                print(f"[gemini] {model}: bad output ({e}), trying next"); last_err = f"{model}: bad output"
        wait = 10 * (rnd + 1)
        print(f"[gemini] round {rnd + 1} failed, waiting {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"Gemini failed on all models. Last error: {last_err}")

def _fmt(prompt, item, acc):
    return prompt.format(name=acc.get("name", "Tech News"), niche=acc.get("niche", "tech news"),
                         language=acc.get("language", "simple English"), title=item["title"],
                         summary=item["summary"] or "(none provided)", source=item["source"])

def _caption(d, item):
    tags = [("#" + t.lstrip("#").replace(" ", "")) for t in d["hashtags"]][:8]
    if len(tags) < 5:
        raise ValueError("fewer than 5 hashtags")
    caption = str(d["caption"]).strip() + f"\n\nSource: {item['source']}"   # always credit the source
    return (caption + "\n\n" + " ".join(tags))[:2200], tags

def validate(d, item):
    bullets = [str(b).strip() for b in d["bullets"]][:3]
    if len(bullets) < 3:
        raise ValueError("fewer than 3 bullets")
    caption, tags = _caption(d, item)
    return dict(image_title=" ".join(str(d["image_title"]).split()[:8]), bullets=bullets, caption=caption, hashtags=tags)

def validate_reel(d, item):
    points = [str(p).strip() for p in d["points"] if str(p).strip()][:4]
    if len(points) < 3:
        raise ValueError("fewer than 3 points")
    caption, tags = _caption(d, item)
    return dict(hook=" ".join(str(d["hook"]).split()[:9]), points=points,
                outro=" ".join(str(d["outro"]).split()[:9]), caption=caption, hashtags=tags)

def _generate(prompt, check, item, acc, tries=3):
    for i in range(tries):                      # a good HTTP answer can still have bad content: ask again
        try:
            return check(_ask(_fmt(prompt, item, acc)), item)
        except (KeyError, ValueError, TypeError) as e:
            print(f"[gemini] invalid content ({e}), asking again")
    raise RuntimeError("Gemini returned invalid content 3 times")

def generate(item, acc=None):
    return _generate(POST_PROMPT, validate, item, acc or {})

def generate_reel(item, acc=None):
    return _generate(REEL_PROMPT, validate_reel, item, acc or {})
