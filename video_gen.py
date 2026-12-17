"""Reel renderer: builds the data file, runs `node video/render.js` (Puppeteer + FFmpeg), grabs a cover frame."""
import json, os, random, subprocess, tempfile
from pathlib import Path
import config

HTML = config.ROOT / "video" / "reel.html"
ASSETS = config.ROOT / "assets"

def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)

def _code_lines(content):
    import highlight
    return highlight.highlight(content["code"], content.get("code_lang", "python")) if content.get("code") else None

def pick_music(mood="auto"):
    """assets/music/<mood>/*.mp3 ('auto' = any mood folder, or loose files in assets/music). None = silent."""
    exts = {".mp3", ".m4a", ".wav", ".aac"}
    base = ASSETS / "music"
    if mood not in ("auto", "") and (base / mood).is_dir():
        files = [p for p in (base / mood).iterdir() if p.suffix.lower() in exts]
    else:
        files = [p for p in base.rglob("*") if p.suffix.lower() in exts] if base.exists() else []
    return random.choice(sorted(files)) if files else None

def remux(video_in, music_path, out_path):
    """Swap the audio of an existing MP4 (video stream is copied, so no re-render)."""
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video_in)], text=True)
    dur = float(out.strip())
    args = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_in)]
    if music_path:
        args += ["-stream_loop", "-1", "-i", str(music_path)]
    else:
        args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    args += ["-t", f"{dur:.2f}", "-af", f"afade=t=in:d=0.5,afade=t=out:st={dur - 1.5:.2f}:d=1.5", "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out_path)]
    subprocess.run(args, check=True)
    return out_path

def _pick(folder, exts):
    files = sorted(p for p in (ASSETS / folder).glob("*") if p.suffix.lower() in exts)
    return random.choice(files) if files else None

def build_data(content, topic, acc, cat, series_no, logo=None, layout=None, music=None):
    bg = _pick("backgrounds", {".jpg", ".jpeg", ".png", ".webp"})          # optional asset packs
    font = ASSETS / "font-bold.ttf"
    return dict(fps=int(os.environ.get("REEL_FPS", 30)),
                c1=_hex(cat["c1"]), c2=_hex(cat["c2"]), accent=_hex(cat["accent"]), icon=cat["icon"],
                label=cat["label"], series_no=series_no if cat.get("numbered") else None,
                layout=layout if layout in ("focus", "stack", "code") else cat.get("video", "focus"),
                name=acc["name"], handle=acc["handle"], source=topic.get("source", ""),
                hook=content["title"], points=content["points"], outro=content["outro"],
                code_lines=_code_lines(content), code_lang=content.get("code_lang"), note=content.get("note", ""), output=content.get("output", ""),
                bg=bg.as_uri() if bg else None, music=str(music) if music else None,
                font=font.as_uri() if font.exists() else None,
                logo=Path(logo).as_uri() if logo and Path(logo).exists() else None)

def render(content, topic, acc, cat, series_no, out_path, logo=None, layout=None, music=None):
    """Returns (mp4_path, cover_jpg_path)."""
    out = Path(out_path); out.parent.mkdir(exist_ok=True, parents=True)
    data = build_data(content, topic, acc, cat, series_no, logo, layout, music)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(data, f); data_path = f.name
    try:
        subprocess.run(["node", "render.js", str(HTML), data_path, str(out)],
                       cwd=config.ROOT / "video", check=True, timeout=1200)
    finally:
        os.unlink(data_path)
    cover = out.with_suffix(".jpg")           # frame at 2.4s: the hook is fully on screen
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.4", "-i", str(out), "-frames:v", "1", "-q:v", "2",
                    str(cover)], check=True)
    return out, cover
