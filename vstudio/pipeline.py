"""End-to-end maths reel: storyboard -> voice-over -> audio-first timeline -> audio mix -> HTML scenes -> MP4 -> QA."""
import json, os, subprocess, tempfile
from pathlib import Path
import config
from . import narration, tts, timeline, audio, qa

HTML = config.ROOT / "video" / "math.html"

def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)

def build(plan, rng, copy, vcfg):
    """Storyboard with real voice clips; returns (scenes, total seconds)."""
    scenes = narration.build_storyboard(plan, rng, copy, examples=vcfg.get("examples", 3))
    style, provider = vcfg.get("style") or tts.DEFAULT_STYLE, vcfg.get("tts")
    voices = {"gemini": vcfg.get("voice", "Puck"), "edge": vcfg.get("edge_voice", tts.EDGE_VOICES[0])}
    for sc in scenes:
        for b in sc["beats"]:
            b["wav"], b["dur"] = tts.synth(b["text"], voices["gemini"], style, provider, voices=voices, rate=vcfg.get("rate", "+0%"))
    return scenes, timeline.assign(scenes)

def _data(scenes, total, acc, cat, series_no, logo, qa_out):
    out_scenes = []
    for sc in scenes:
        cues = {k: v for b in sc["beats"] for k, v in b["cues"].items()}
        out_scenes.append(dict(id=sc["id"], kind=sc["kind"], pill=sc["pill"], plan=sc["plan"], start=sc["start"], end=sc["end"], cues=cues,
                               beats=[dict(start=b["start"], end=b["end"], cues=b["cues"],
                                           tokens=[dict(t=t["t"], s_t=t["s_t"], e_t=t["e_t"]) for t in b["tokens"]]) for b in sc["beats"]]))
    qa_times = [b["end"] - 0.15 for sc in scenes for b in sc["beats"]] + [(sc["start"] + sc["end"]) / 2 for sc in scenes]
    font = config.ROOT / "assets" / "font-bold.ttf"
    return dict(fps=int(os.environ.get("REEL_FPS", 30)), duration=total, handle=acc["handle"], name=acc["name"], initials=acc.get("initials"),
                label=cat["label"] + (f"  #{series_no}" if series_no else ""), c1=_hex(cat["c1"]), c2=_hex(cat["c2"]),
                font=font.as_uri() if font.exists() else None, scenes=out_scenes, no_audio=True,
                qa_out=str(qa_out), qa_times=sorted(qa_times))

def make(plan, rng, copy, acc, vcfg, cat, series_no, out_dir, stamp, music=None, logo=None):
    """Returns dict(mp4, cover, stem, qa, duration, scenes)."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    scenes, total = build(plan, rng, copy, vcfg)
    work = out_dir / f"{stamp}-work"; work.mkdir(exist_ok=True)
    voice = audio.voice_track(scenes, total, work / "voice.wav")
    sfx = audio.sfx_track(timeline.all_cues(scenes), total, work / "sfx.wav") if vcfg.get("sfx", True) else None
    if sfx is None:
        sfx = work / "sfx.wav"; audio._write(sfx, __import__("array").array("h", [0]) * int(total * audio.RATE))
    stem = audio.stem(voice, sfx, out_dir / f"{stamp}-stem.m4a", total)
    final_audio = audio.mix_music(stem, music, work / "final.m4a", total)
    qa_file = work / "qa.json"
    data = _data(scenes, total, acc, cat, series_no, logo, qa_file)
    data["fps"] = int(os.environ.get("REEL_FPS") or vcfg.get("fps", 30))          # 24 renders ~20% faster
    data_path = work / "data.json"; data_path.write_text(json.dumps(data))
    silent = work / "silent.mp4"
    subprocess.run(["node", "render.js", str(HTML), str(data_path), str(silent)], cwd=config.ROOT / "video", check=True, timeout=2400)
    mp4 = audio.mux(silent, final_audio, out_dir / f"{stamp}.mp4")
    cover = mp4.with_suffix(".jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.3", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(cover)], check=True)
    issues = qa.check(mp4, json.loads(qa_file.read_text()) if qa_file.exists() else [])
    audio_info = dict(voice=f"{tts.LAST.get('provider', '?')} {tts.LAST.get('voice', '')}".strip(), loudness=qa.mean_volume(mp4))
    return dict(audio=audio_info, mp4=mp4, cover=cover, stem=stem, qa=issues, duration=total, scenes=scenes, work=work)

def remix(stem, music, video_in, out_path, total):
    """Swap the music of a finished maths reel: stem (voice+sfx) + new music, video stream copied (no re-render)."""
    out_path = Path(out_path)
    mixed = audio.mix_music(stem, music, out_path.with_suffix(".m4a"), total)
    return audio.mux(video_in, mixed, out_path)
