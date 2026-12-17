"""Builds the audio: voice clips placed on the timeline, tiny sound effects on every reveal, optional music that ducks
under the voice, loudness-normalised. Also keeps a 'stem' (voice+sfx only) so the music can be swapped later without re-rendering."""
import array, math, subprocess, wave
from pathlib import Path
from .tts import RATE

def _read(path):
    with wave.open(str(path)) as w:
        s = array.array("h"); s.frombytes(w.readframes(w.getnframes()))
    return s

def _write(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(samples.tobytes())

def voice_track(scenes, total, out):
    track = array.array("h", [0]) * int(total * RATE)
    for sc in scenes:
        for b in sc["beats"]:
            s = _read(b["wav"]); i = int(b["start"] * RATE)
            track[i:i + len(s)] = s[:max(0, len(track) - i)]
    _write(out, track)
    return out

def _blip(kind):
    """Short synthetic sounds: 'pop' (reveal), 'ding' (answer), 'thud' (warning)."""
    spec = {"pop": [(880, 0.07, 0.30)], "ding": [(784, 0.18, 0.30), (1175, 0.30, 0.30)], "thud": [(110, 0.22, 0.60)]}[kind]
    out = array.array("h"); offset = 0
    for f, dur, amp in spec:
        n = int(RATE * dur)
        for k in range(n):
            env = math.exp(-5 * k / n) * min(1, k / 80)
            v = int(32767 * amp * 0.5 * env * math.sin(2 * math.pi * f * k / RATE))
            if offset + k < len(out): out[offset + k] += v
            else: out.append(v)
        offset += int(n * 0.55) if kind == "ding" else 0
    return out

SFX_FOR = {"answer": "ding", "two_digit": "thud", "carry": "pop", "fixed": "pop"}

def sfx_track(cues, total, out):
    track = array.array("h", [0]) * int(total * RATE)
    for name, t in cues:
        blip = _blip(SFX_FOR.get(name, "pop")); i = int(t * RATE)
        for k, v in enumerate(blip):
            if i + k < len(track):
                track[i + k] = max(-32768, min(32767, track[i + k] + v))
    _write(out, track)
    return out

def _run(args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

def stem(voice_wav, sfx_wav, out_m4a, total):
    """voice + sfx -> aac (this file is kept so the music can be changed later)."""
    _run(["-i", str(voice_wav), "-i", str(sfx_wav), "-filter_complex",
          "[1:a]volume=0.55[s];[0:a][s]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[o]",
          "-map", "[o]", "-t", f"{total:.2f}", "-c:a", "aac", "-b:a", "160k", str(out_m4a)])
    return out_m4a

def mix_music(stem_audio, music, out_m4a, total):
    """stem + music (ducked under the voice, faded at the end) -> final audio. No music: just the stem."""
    if not music:
        _run(["-i", str(stem_audio), "-t", f"{total:.2f}", "-c:a", "aac", "-b:a", "160k", str(out_m4a)]); return out_m4a
    g = ("[1:a]volume=0.5,afade=t=in:d=0.6,afade=t=out:st={fo:.2f}:d=1.2[m];[0:a]asplit=2[v][sc];"
         "[m][sc]sidechaincompress=threshold=0.03:ratio=9:attack=15:release=450[d];"
         "[v][d]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[o]").format(fo=max(0, total - 1.4))
    _run(["-i", str(stem_audio), "-stream_loop", "-1", "-i", str(music), "-filter_complex", g,
          "-map", "[o]", "-t", f"{total:.2f}", "-c:a", "aac", "-b:a", "160k", str(out_m4a)])
    return out_m4a

def _duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], text=True))

def mux(video, audio, out):
    """Video (copied, not re-encoded) + audio. Length = the shorter of the two, set explicitly with -t
    (-shortest can cut seconds off the video at low frame rates)."""
    dur = min(_duration(video), _duration(audio))
    _run(["-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
          "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)])
    return out
