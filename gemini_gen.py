"""Phase 3: rewrite the news in original words with Gemini, returning strict JSON."""
import json, re, time, requests
from config import GEMINI_API_KEY

API = "https://generativelanguage.googleapis.com/v1beta"
HDR = {"x-goog-api-key": GEMINI_API_KEY}


PROMPT = """You write for a tech news Instagram page aimed at curious Indian readers.
Rewrite the news below COMPLETELY in your own simple words. Never copy sentences from the source.
Do not invent facts beyond what the headline and summary support.

Headline: {title}
Summary: {summary}
Source: {source}

Return ONLY JSON with exactly these keys:
{{
  "image_title": "punchy headline for the image, MAX 7 words",
  "bullets": ["3 short bullets, each under 14 words, simple language"],
  "caption": "Line 1: a hook. Then a 2-line plain explanation. Then a call to action (follow/save/share/comment question).",
  "hashtags": ["5 to 8 relevant hashtags, each starting with #"]
}}"""

TEXT_MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
IMAGE_MODEL = "gemini-3.1-flash-image"      # not used yet, see note below

RETRYABLE = (429, 500, 502, 503, 504)

def _call(model, item):
    body = {"contents": [{"parts": [{"text": PROMPT.format(
                title=item["title"], summary=item["summary"] or "(none provided)", source=item["source"])}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8,
                                 "maxOutputTokens": 1024}}
    return requests.post(f"{API}/models/{model}:generateContent", json=body, headers=HDR,
                         timeout=(10, 45))     # 10s connect, 45s read

def generate(item, rounds=3):
    last_err = None
    for rnd in range(rounds):
        for model in TEXT_MODELS:
            try:
                r = _call(model, item)
            except (requests.Timeout, requests.ConnectionError) as e:
                print(f"[gemini] {model}: {type(e).__name__}, trying next")
                last_err = f"{model}: {type(e).__name__}"
                continue
            if r.status_code == 404:
                print(f"[gemini] {model}: not found, skipping")
                continue
            if r.status_code in RETRYABLE:
                print(f"[gemini] {model}: HTTP {r.status_code}, trying next")
                last_err = f"{model}: HTTP {r.status_code}"
                continue
            r.raise_for_status()               # 400/401/403 = real problem (key, request)
            try:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                result = validate(json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()), item)
                print(f"[gemini] OK with {model}")
                return result
            except (KeyError, IndexError, ValueError, json.JSONDecodeError) as e:
                print(f"[gemini] {model}: bad output ({e}), trying next")
                last_err = f"{model}: bad output"
        wait = 10 * (rnd + 1)
        print(f"[gemini] round {rnd + 1} failed, waiting {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"Gemini failed on all models. Last error: {last_err}")
def validate(d, item):
    title = " ".join(str(d["image_title"]).split()[:8])
    bullets = [str(b).strip() for b in d["bullets"]][:3]
    if len(bullets) < 3:
        raise ValueError("Gemini returned fewer than 3 bullets")
    tags = [("#" + t.lstrip("#").replace(" ", "")) for t in d["hashtags"]][:8]
    if len(tags) < 5:
        raise ValueError("Gemini returned fewer than 5 hashtags")
    caption = str(d["caption"]).strip()
    caption += f"\n\nSource: {item['source']}"           # safety rule: always credit the source
    caption += "\n\n" + " ".join(tags)
    return dict(image_title=title, bullets=bullets, caption=caption[:2200], hashtags=tags)
