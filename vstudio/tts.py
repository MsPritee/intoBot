"""Voice-over. Providers: 'gemini' (Gemini 3.8 TTS, same API key) and 'fake' (offline test voice: tones, no speech).
Every clip is cached, trimmed of silence and normalised to 24 kHz mono 16-bit WAV."""
import array, asyncio, base64, hashlib, io, math, os, re, subprocess, tempfile, time, wave
from pathlib import Path
import requests
import config
from . import devanagari

API = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
RATE = 24000
CACHE = config.VIDEOS / "_tts"
LAST = {}                                   # provider/voice of the most recent clip (shown in the review message)
DEFAULT_STYLE = ("Friendly, energetic Indian maths teacher speaking natural Hinglish at a clear, medium pace; "
                 "a little excited when revealing an answer")
VOICES_TO_TRY = ["Puck", "Charon", "Fenrir", "Kore", "Aoede", "Sulafat"]          # Gemini voices
EDGE_VOICES = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"]                           # Microsoft Edge voices: free, no key
DEFAULT_CHAIN = "edge,gemini"                                                        # first one that works wins

def chain(spec=None):
    """'edge,gemini' -> ['edge', 'gemini']. The TTS_PROVIDER environment variable wins (handy for tests)."""
    return [p.strip() for p in (os.environ.get("TTS_PROVIDER") or spec or DEFAULT_CHAIN).split(",") if p.strip()]

def default_voices(provider):
    return {"edge": EDGE_VOICES, "gemini": VOICES_TO_TRY}.get(provider, ["default"])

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
                    body = r.text
                    if "limit: 0" in body or "PerDay" in body or "per day" in body.lower():
                        raise RuntimeError(f"Gemini TTS: the free daily limit is used up ({model}). Use the free 'edge' voice instead "
                                           f"(accounts.json -> video.tts = \"edge,gemini\"). Details: {_err(r)}")
                    m = re.search(r'"retryDelay":\s*"(\d+)', body)                     # per-minute limit: Google says how long to wait
                    wait = min(70, int(m.group(1)) + 2) if m else min(30, 8 * (attempt + 1))
                    problems.append(f"{model}: 429 rate limit, waited {wait}s - {_err(r)}"); time.sleep(wait); continue
                if r.status_code >= 500:
                    problems.append(f"{model}: HTTP {r.status_code}"); time.sleep(4 * (attempt + 1)); continue
                problems.append(f"{model}/{schema}: HTTP {r.status_code} - {_err(r)}")
                break                                       # 400/403/404: retrying the same request will not help
    raise RuntimeError("Gemini TTS failed. What each attempt said:\n" + "\n".join(dict.fromkeys(problems[-8:])))

def _edge(text, voice, rate="+0%"):
    """Microsoft Edge neural voice (pip install edge-tts). Free, no key. Returns MP3 bytes."""
    import edge_tts
    async def go(path):
        await edge_tts.Communicate(text, voice, rate=rate).save(path)
    last = None
    for attempt in range(4):
        fd, path = tempfile.mkstemp(suffix=".mp3"); os.close(fd)
        try:
            asyncio.run(go(path))
            data = open(path, "rb").read()
            if len(data) < 1500:
                raise RuntimeError("empty audio")
            return data
        except Exception as e:
            last = e; time.sleep(2 * (attempt + 1))
        finally:
            if os.path.exists(path): os.unlink(path)
    raise RuntimeError(f"Edge TTS failed ({voice}): {type(last).__name__}: {last}")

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

def _voice_for(provider, voice, voices):
    if voices and voices.get(provider):
        return voices[provider]
    if provider == "edge":
        return voice if voice and "-" in voice else EDGE_VOICES[0]          # a Gemini name like 'Puck' means nothing to Edge
    return voice if voice and "-" not in voice else VOICES_TO_TRY[0]

def synth(text, voice="Puck", style=DEFAULT_STYLE, provider=None, delay=0.4, voices=None, rate="+0%"):
    """-> (wav path, seconds). `provider` may be a chain like 'edge,gemini'. Cached by text+voice+provider."""
    CACHE.mkdir(parents=True, exist_ok=True)
    errors = []
    for p in chain(provider):
        v = _voice_for(p, voice, voices)
        spoken = devanagari.convert(text) if p == "edge" else text            # Hindi voices want Devanagari
        key = hashlib.sha1(f"{p}|{v}|{rate}|{style if p == 'gemini' else ''}|{spoken}".encode()).hexdigest()[:16]
        out = CACHE / f"{key}.wav"
        try:
            if not out.exists():
                raw = CACHE / f"{key}.raw"
                raw.write_bytes(_fake(spoken) if p == "fake" else _edge(spoken, v, rate) if p == "edge" else _gemini(spoken, v, style))
                normalise(raw, out); raw.unlink()
                if p == "gemini":
                    time.sleep(delay)                                         # be gentle with the free-tier rate limit
            d = duration(out)
            if d < 0.3:
                raise RuntimeError(f"almost empty clip for: {text[:50]}")
            LAST.update(provider=p, voice=v)
            return out, d
        except Exception as e:
            errors.append(f"[{p}] {e}")
            print(f"[tts] {p} failed, trying the next one: {str(e)[:160]}")
    raise RuntimeError("No voice provider worked:\n" + "\n".join(errors))
