"""Voice-over. Providers: 'gemini' (Gemini 3.8 TTS, same API key) and 'fake' (offline test voice: tones, no speech).
Every clip is cached, trimmed of silence and normalised to 24 kHz mono 16-bit WAV."""
import array, base64, hashlib, io, math, os, subprocess, time, wave
from pathlib import Path
import requests
import config

API = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
RATE = 24000
CACHE = config.VIDEOS / "_tts"
DEFAULT_STYLE = ("Friendly, energetic Indian maths teacher speaking natural Hinglish at a clear, medium pace; "
                 "a little excited when revealing an answer")
VOICES_TO_TRY = ["Puck", "Charon", "Fenrir", "Kore", "Aoede", "Sulafat"]

def _headers():
    return {"x-goog-api-key": config.GEMINI_API_KEY}

def _body(text, voice, style, schema):
    part = {"text": text, "speechMetadata": {"style": style}}
    voice_cfg = {"voice": voice} if schema == "new" else {"prebuiltVoiceConfig": {"voiceName": voice}}
    return {"contents": [{"role": "user", "parts": [part]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": voice_cfg}}}

def _to_wav_bytes(data):
    """Gemini 3.8 returns a WAV file; older models return raw 16-bit PCM at 24 kHz. Accept both."""
    if data[:4] == b"RIFF":
        return data
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(data)
    return buf.getvalue()

def _err(r):
    try:
        return r.json()["error"]["message"][:220]
    except Exception:
        return r.text[:220]

def _gemini(text, voice, style):
    """Tries each model with the new and the old request shape. Every failure is remembered and reported in full."""
    problems = []
    for model in MODELS:
        for schema in ("new", "old"):                     # 'old' = pre-3.8 request shape, used only if the new one is refused
            for attempt in range(3):
                try:
                    r = requests.post(f"{API}/models/{model}:generateContent", headers=_headers(),
                                      json=_body(text, voice, style, schema), timeout=(10, 90))
                except (requests.Timeout, requests.ConnectionError) as e:
                    problems.append(f"{model}: {type(e).__name__}"); time.sleep(3 * (attempt + 1)); continue
                if r.ok:
                    try:
                        part = r.json()["candidates"][0]["content"]["parts"][0]
                        return _to_wav_bytes(base64.b64decode((part.get("inlineData") or part["inline_data"])["data"]))
                    except (KeyError, IndexError, ValueError) as e:
                        problems.append(f"{model}: unexpected answer ({e}) {r.text[:120]}"); break
                if r.status_code == 429:
                    if "limit: 0" in r.text or "RESOURCE_EXHAUSTED" in r.text and "billing" in r.text.lower():
                        raise RuntimeError(f"Gemini TTS quota is 0 for this API key ({model}). The free tier may not include TTS - "
                                           f"enable billing for the key's project in Google AI Studio. Details: {_err(r)}")
                    problems.append(f"{model}: 429 rate limit - {_err(r)}"); time.sleep(min(30, 8 * (attempt + 1))); continue
                if r.status_code >= 500:
                    problems.append(f"{model}: HTTP {r.status_code}"); time.sleep(4 * (attempt + 1)); continue
                problems.append(f"{model}/{schema}: HTTP {r.status_code} - {_err(r)}")
                break                                       # 400/403/404: retrying the same request will not help
    raise RuntimeError("Gemini TTS failed. What each attempt said:\n" + "\n".join(dict.fromkeys(problems[-8:])))

def _fake(text):
    """Offline stand-in: a soft tone per word (length follows the text), so timing code can be tested without internet."""
    words = text.split() or ["x"]
    out = array.array("h")
    for i, w in enumerate(words):
        n = int(RATE * (0.07 * len(w) + 0.05))
        f = 150 + (hash(w) % 90)
        for k in range(n):
            env = min(1, k / 300, (n - k) / 300)
            out.append(int(6000 * env * math.sin(2 * math.pi * f * k / RATE)))
        out.extend([0] * int(RATE * (0.18 if w[-1:] in ".?!," else 0.04)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(out.tobytes())
    return buf.getvalue()

def normalise(src, dst):
    """Any WAV -> 24 kHz mono s16, with silence trimmed at both ends (keeps captions and cues tight)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst)) as w:
        s = array.array("h"); s.frombytes(w.readframes(w.getnframes()))
    thr = 450
    lo = next((i for i, v in enumerate(s) if abs(v) > thr), 0)
    hi = next((i for i in range(len(s) - 1, -1, -1) if abs(s[i]) > thr), len(s) - 1)
    lo, hi = max(0, lo - int(RATE * 0.04)), min(len(s), hi + int(RATE * 0.10))
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(s[lo:hi].tobytes())
    return dst

def duration(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()

def synth(text, voice="Puck", style=DEFAULT_STYLE, provider=None, delay=0.4):
    """-> (wav path, seconds). Cached by text+voice+style+provider."""
    provider = os.environ.get("TTS_PROVIDER") or provider or "gemini"     # the env var wins (handy for offline tests)
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{provider}|{MODELS[0]}|{voice}|{style}|{text}".encode()).hexdigest()[:16]
    out = CACHE / f"{key}.wav"
    if not out.exists():
        raw = CACHE / f"{key}.raw.wav"
        raw.write_bytes(_fake(text) if provider == "fake" else _gemini(text, voice, style))
        normalise(raw, out); raw.unlink()
        if provider != "fake":
            time.sleep(delay)                              # be gentle with the free-tier rate limit
    d = duration(out)
    if d < 0.3:
        raise RuntimeError(f"TTS returned an almost empty clip for: {text[:50]}")
    return out, d
