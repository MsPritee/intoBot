"""Audio-first timeline: scene/beat start times come from the real voice-over lengths; word times (for karaoke captions)
and cue times (when each visual appears) are estimated inside each beat from the spoken text."""
LEAD, BEAT_GAP, SCENE_GAP, TAIL = 0.45, 0.22, 0.35, 1.0

def _weights(tokens):
    ws = []
    for tk in tokens:
        n = max(2, len((tk["s"] or tk["t"]).replace(" ", "")))
        end = tk["t"][-1:]
        ws.append(n + (5 if end in ".?!" else 2 if end in ",:" else 0))      # a pause after punctuation
    return ws

def assign(scenes):
    """scenes[].beats[] must have 'dur' (seconds of voice). Adds start/end, token times and cue times. Returns total duration."""
    t = LEAD
    for sc in scenes:
        sc["start"] = t
        for b in sc["beats"]:
            b["start"], b["end"] = t, t + b["dur"]
            ws = _weights(b["tokens"]); total = sum(ws); acc = 0
            b["cues"] = {}
            for tk, w in zip(b["tokens"], ws):
                tk["s_t"] = b["start"] + b["dur"] * acc / total          # token start (absolute seconds)
                acc += w
                tk["e_t"] = b["start"] + b["dur"] * acc / total
                if tk["cue"]:
                    b["cues"][tk["cue"]] = max(b["start"], tk["s_t"] - 0.05)
            t = b["end"] + BEAT_GAP
        sc["end"] = t - BEAT_GAP + SCENE_GAP
        t = sc["end"]
    return t + TAIL

def all_cues(scenes):
    """[(name, absolute time)] for sound effects."""
    return [(name, tm) for sc in scenes for b in sc["beats"] for name, tm in b["cues"].items()]
