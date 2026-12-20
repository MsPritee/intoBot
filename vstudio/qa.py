"""Automatic checks before a video is shown to you. Returns [(level, message)], level = 'error' | 'warn'."""
import json, re, subprocess

def _probe(path):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                                            "-of", "json", str(path)], text=True))
    kinds = [s["codec_type"] for s in j["streams"]]
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    return float(j["format"]["duration"]), kinds, (v["width"], v["height"])

def mean_volume(path):
    """Average loudness in dB of the audio track (None when there is no audio)."""
    vol = subprocess.run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", vol)
    return float(m.group(1)) if m else None

def check(path, layout_issues=(), min_s=20, max_s=90):
    out = []
    dur, kinds, (w, h) = _probe(path)
    if "audio" not in kinds: out.append(("error", "no audio track"))
    if (w, h) != (1080, 1920): out.append(("error", f"size is {w}x{h}, expected 1080x1920"))
    if dur < min_s: out.append(("warn", f"short video ({dur:.0f}s)"))
    if dur > max_s: out.append(("warn", f"long video ({dur:.0f}s) - viewers may drop off"))
    vol = subprocess.run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", vol)
    if m:
        mean = float(m.group(1))
        if mean < -30: out.append(("error", f"audio almost silent ({mean:.0f} dB)"))
        elif mean < -24: out.append(("warn", f"audio quiet ({mean:.0f} dB)"))
    blk = subprocess.run(["ffmpeg", "-i", str(path), "-vf", "blackdetect=d=0.8:pix_th=0.04", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    if "black_start" in blk: out.append(("warn", "black frames detected"))
    for msg in list(dict.fromkeys(layout_issues))[:6]:
        out.append(("error", f"layout: {msg}"))
    return out
