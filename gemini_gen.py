"""Gemini: one content pack per post (title, points, outro, caption, hashtags, optional code), caption rewrites,
topic suggestions. Model rotation + retries; every answer is validated before use."""
import json, re, time, requests
from config import GEMINI_API_KEY

API = "https://generativelanguage.googleapis.com/v1beta"
HDR = {"x-goog-api-key": GEMINI_API_KEY}
TEXT_MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
RETRYABLE = (429, 500, 502, 503, 504)

def _ask(prompt, rounds=3):
    """Send the prompt to Gemini, rotating models on 404/5xx/timeouts; returns the parsed JSON dict."""
    last_err = None
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8, "maxOutputTokens": 3072}}
    for rnd in range(rounds):
        for model in TEXT_MODELS:
            try:
                r = requests.post(f"{API}/models/{model}:generateContent", json=body, headers=HDR, timeout=(10, 60))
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

def _intro(acc, tcfg):
    voice = tcfg.get("voice") or acc.get("voice") or "friendly, simple, no hype"
    return (f'You write for the Instagram page "{acc.get("name", "Tech")}" ({tcfg.get("niche") or acc.get("niche", "tech")}). '
            f'Audience: curious Indian readers. Write in: {tcfg.get("language") or acc.get("language", "simple English")}.\n'
            f'Voice: {voice}.\n')

def build_prompt(topic, acc, tcfg, fmt, feedback=None):
    p = _intro(acc, tcfg)
    if topic.get("evergreen"):
        p += (f'\nContent type: {tcfg.get("label")}. Teach this topic in a short, clear, practical way a beginner understands.\n'
              f'Topic: {topic["title"]}\nDo not invent statistics or product claims.\n')
    else:
        p += ("\nRewrite the news below COMPLETELY in your own simple words. Never copy sentences from the source. "
              "Do not invent facts beyond what the headline and summary support.\n"
              f'Headline: {topic["title"]}\nSummary: {topic["summary"] or "(none provided)"}\nSource: {topic["source"]}\n')
    code = tcfg.get("code_lang")
    p += ('\nReturn ONLY JSON with exactly these keys:\n{\n'
          '  "title": "punchy headline for the first screen, MAX 7 words",\n'
          '  "points": ["3 points (4 only if really needed), each MAX 12 words, one idea each, simple words"],\n'
          '  "outro": "one short call-to-action line for the last screen, MAX 8 words",\n'
          '  "caption": "Line 1: a hook. Then a 2-line plain explanation. Then a call to action (follow/save/share/comment question).",\n'
          '  "hashtags": ["5 to 8 relevant hashtags, each starting with #"]')
    if code:
        extra = " It runs on SQLite, so avoid vendor-specific syntax." if code == "sql" else ""
        p += (f',\n  "code": "the {code} snippet, MAX 10 lines, each line MAX 44 characters, must run as-is.{extra}",\n'
              '  "setup": "' + ("SQL statements that create and fill the small sample tables the snippet uses (not shown to readers)"
                                 if code == "sql" else "leave empty") + '",\n'
              '  "note": "one line, MAX 12 words, saying what the snippet does"')
    p += "\n}"
    if feedback:
        p += f"\n\nYour previous snippet failed with this error, fix it: {feedback}"
    return p

def compose_caption(body, source, hashtags):
    out = body.strip()
    if source:
        out += f"\n\nSource: {source}"                      # news posts always credit the source
    return (out + "\n\n" + " ".join(hashtags))[:2200]

def validate_pack(d, topic, tcfg):
    points = [str(p).strip() for p in d["points"] if str(p).strip()][:4]
    if len(points) < 3:
        raise ValueError("fewer than 3 points")
    tags = [("#" + t.lstrip("#").replace(" ", "")) for t in d["hashtags"]][:8]
    if len(tags) < 5:
        raise ValueError("fewer than 5 hashtags")
    pack = dict(title=" ".join(str(d["title"]).split()[:8]), points=points,
                outro=" ".join(str(d["outro"]).split()[:9]), caption_body=str(d["caption"]).strip(), hashtags=tags,
                source=topic.get("source", ""))
    pack["caption"] = compose_caption(pack["caption_body"], pack["source"], tags)
    if tcfg.get("code_lang"):
        code = str(d["code"]).strip("\n")
        lines = code.split("\n")
        if not code.strip() or len(lines) > 12 or max(len(l) for l in lines) > 50:
            raise ValueError("code snippet missing or too long")
        pack.update(code=code, setup=str(d.get("setup", "")), note=" ".join(str(d.get("note", "")).split()[:14]),
                    code_lang=tcfg["code_lang"])
    return pack

def generate_pack(topic, acc, tcfg, fmt, feedback=None, tries=3):
    prompt = build_prompt(topic, acc, tcfg, fmt, feedback)
    for _ in range(tries):             # a good HTTP answer can still have bad content: ask again
        try:
            return validate_pack(_ask(prompt), topic, tcfg)
        except (KeyError, ValueError, TypeError) as e:
            print(f"[gemini] invalid content ({e}), asking again")
    raise RuntimeError("Gemini returned invalid content 3 times")

CAPTION_MODES = {"short": "Make it much shorter: max 3 short lines, max 220 characters, keep one call to action.",
                 "fun": "Make it playful and witty with 1 or 2 fitting emojis, same facts, keep a call to action.",
                 "redo": "Write a completely different caption with a new hook and a new angle, same facts."}

def rewrite_caption(pack, acc, tcfg, mode):
    p = (_intro(acc, tcfg) + f'\nRewrite this Instagram caption body (no hashtags, no source line).\n{CAPTION_MODES[mode]}\n'
         f'Post title: {pack["title"]}\nCurrent caption:\n{pack["caption_body"]}\n\nReturn ONLY JSON: {{"caption": "..."}}')
    body = str(_ask(p)["caption"]).strip()
    if not body:
        raise ValueError("empty caption")
    return body

def suggest_topic(acc, tcfg, recent):
    p = (_intro(acc, tcfg) + f'\nSuggest ONE new, specific topic for a "{tcfg.get("label")}" post that a beginner would find useful. '
         "It must be different from all of these already-used topics:\n- " + "\n- ".join(recent[-40:] or ["(none yet)"]) +
         '\n\nReturn ONLY JSON: {"topic": "short specific title, MAX 10 words"}')
    t = " ".join(str(_ask(p)["topic"]).split())
    if not t:
        raise ValueError("empty topic")
    return t


def generate_math_copy(plan, acc, tcfg, tries=3):
    """Hook line, title, caption and hashtags for a maths reel. Gemini never writes a number result: the hook must have no
    digits and the caption must not contain the challenge answer."""
    cta = plan["cta"]
    solved = ", ".join(f'{plan[k]["a"]} x {plan[k]["b"]}' for k in ("ex1", "ex3", "ex4"))
    prompt = (_intro(acc, tcfg) +
        "\nWrite the copy for an Instagram Reel that teaches a mental-maths trick: multiplying two numbers between 11 and 19 with a "
        "LEFT box and a RIGHT box (left = one number + the other number's difference from 10; right = product of the two differences; "
        "the right box has only ONE seat, so an extra digit moves to the left).\n"
        f"Solved in the video: {solved}. Challenge for viewers (never reveal its answer): {cta['a']} x {cta['b']}.\n"
        'Return ONLY JSON: {"hook": "...", "title": "...", "caption": "...", "hashtags": ["..."]}\n'
        "hook: a spoken Hinglish line, MAX 8 words, said right after the problem appears. NO digits, no answer.\n"
        "title: MAX 8 words. caption: a hook line, 2 short lines about the trick, then ask viewers to comment the answer to the challenge. "
        "5 to 8 hashtags.")
    for _ in range(tries):
        try:
            d = _ask(prompt)
            hook = " ".join(str(d["hook"]).split()[:9])
            if re.search(r"\d", hook):
                raise ValueError("hook contains digits")
            body = str(d["caption"]).strip()
            if str(cta["answer"]) in body:
                raise ValueError("caption reveals the challenge answer")
            tags = [("#" + t.lstrip("#").replace(" ", "")) for t in d["hashtags"]][:8]
            if len(tags) < 5 or not body:
                raise ValueError("caption/hashtags incomplete")
            return dict(hook=hook, title=" ".join(str(d["title"]).split()[:9]), caption_body=body, hashtags=tags,
                        caption=compose_caption(body, "", tags))
        except (KeyError, ValueError, TypeError) as e:
            print(f"[gemini] math copy rejected: {e}")
    return None

def default_math_copy(plan):
    cta = plan["cta"]
    body = (f"{cta['a']} x {cta['b']} = ?  Calculator ke bina try karo!\n\nBase-10 trick: left box + right box, aur right mein sirf ek seat.\n\n"
            "Answer comment mein likho, aur follow karo!")
    tags = ["#mathtricks", "#mentalmaths", "#fastmaths", "#mathshorts", "#learnontiktok", "#education", "#studytips"]
    return dict(hook=None, title="Multiplication trick in 3 seconds", caption_body=body, hashtags=tags, caption=compose_caption(body, "", tags))
