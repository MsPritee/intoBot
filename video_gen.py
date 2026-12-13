"""Reel renderer: builds the data file, runs `node video/render.js` (Puppeteer + FFmpeg), grabs a cover frame."""
import json, os, random, subprocess, tempfile
from pathlib import Path
import config

HTML = config.ROOT / "video" / "reel.html"
ASSETS = config.ROOT / "assets"

def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)

def _pick(folder, exts):
    files = sorted(p for p in (ASSETS / folder).glob("*") if p.suffix.lower() in exts)
    return random.choice(files) if files else None

def build_data(content, topic, acc, cat, series_no, logo=None):
    bg = _pick("backgrounds", {".jpg", ".jpeg", ".png", ".webp"})          # optional asset packs
    music = _pick("music", {".mp3", ".m4a", ".wav", ".aac"})
    font = ASSETS / "font-bold.ttf"
    return dict(fps=int(os.environ.get("REEL_FPS", 30)),
                c1=_hex(cat["c1"]), c2=_hex(cat["c2"]), accent=_hex(cat["accent"]), icon=cat["icon"],
                label=cat["label"], series_no=series_no if cat.get("numbered") else None, layout=cat.get("video", "focus"),
                name=acc["name"], handle=acc["handle"], source=topic["source"],
                hook=content["hook"], points=content["points"], outro=content["outro"],
                bg=bg.as_uri() if bg else None, music=str(music) if music else None,
                font=font.as_uri() if font.exists() else None,
                logo=Path(logo).as_uri() if logo and Path(logo).exists() else None)

def render(content, topic, acc, cat, series_no, out_path, logo=None):
    """Returns (mp4_path, cover_jpg_path)."""
    out = Path(out_path); out.parent.mkdir(exist_ok=True, parents=True)
    data = build_data(content, topic, acc, cat, series_no, logo)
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
