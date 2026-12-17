"""Narration as data. A line is a template; numbers become Hindi words for the VOICE but stay digits on SCREEN.
[[name]] marks a cue: the visual with that name appears exactly when the next word is spoken."""
import re
from .hindi import hindi_number

SYMBOLS = {"×": "guna", "+": "plus", "=": "barabar", "−": "minus", "→": ""}
PLACEHOLDER = re.compile(r"\{(\w+)\}")

def speak(template, **vals):
    """-> list of tokens {t: shown text, s: spoken text, cue: name or None}."""
    for k, v in vals.items():                          # free text (e.g. the hook) is inserted before splitting into words
        if isinstance(v, str):
            template = template.replace("{" + k + "}", v)
    tokens, pending = [], None
    for raw in template.split():
        m = re.fullmatch(r"\[\[(\w+)\]\]", raw)
        if m:
            pending = m.group(1)
            continue
        shown = PLACEHOLDER.sub(lambda m: str(vals[m.group(1)]), raw)
        spoken = PLACEHOLDER.sub(lambda m: hindi_number(vals[m.group(1)]), raw)
        spoken = SYMBOLS.get(spoken, spoken)
        if not re.search(r"\w", shown):                # pure punctuation like a dash: skip entirely
            continue
        tokens.append({"t": shown, "s": spoken, "cue": pending})
        pending = None
    if pending:                                        # marker at the very end: attach it to the last word
        tokens[-1]["cue"] = tokens[-1]["cue"] or pending
    return tokens

def spoken_text(tokens):
    return " ".join(t["s"] for t in tokens if t["s"])

# ---- the lines (Roman Hinglish on screen; the voice gets Devanagari numbers) ----------------------------------
HOOK_TAILS = ["Calculator ke bina, sirf teen second mein!", "Bina calculator ke, sirf dimaag se!",
              "Bolo kitna aayega? Calculator mat uthana!"]
HOOK_2 = ["Bas ek rule yaad rakho."]

RULE = ["[[range]] Ye trick {lo} se {hi} ke numbers ke liye hai. [[diffs]] Dekho, number das se kitna upar hai.",
        "[[boxes]] Answer do dibbon mein banta hai: left aur right.",
        "[[seat]] Right box mein sirf ek seat hai, yaani ek digit!"]

EX = {
    "slow": ["[[intro]] Pehla example: {a} guna {b}. [[diffs]] Das se upar: {da} aur {db}.",
             "[[left_calc]] Left: {a} plus {db}, [[left]] barabar {left}.",
             "[[right_calc]] Right: {da} guna {db}, [[right]] barabar {right}.",
             "[[answer]] Answer: {answer}!"],
    "fast": ["[[intro]] Ab tez: {a} guna {b}. [[diffs]] {da} aur {db}. [[left_calc]] Left {a} plus {db}, [[left]] {left}.",
             "[[right_calc]] Right {da} guna {db}, [[right]] {right}. [[answer]] Answer {answer}!"],
    "twist": ["[[intro]] Ab twist: {a} guna {b}. [[diffs]] {da} aur {db}. [[left_calc]] Left {a} plus {db}, [[left]] {left}. [[right_calc]] Right {da} guna {db}, [[right]] {right}.",
              "[[two_digit]] Right mein do digit? Nahi! [[carry]] {right_final} rakho, {carry} left mein bhejo.",
              "[[fixed]] Left {left_final}. [[answer]] Answer {answer}!"],
    "first": ["[[intro]] Ab shuru wala sawaal: {a} guna {b}. [[diffs]] {da} aur {db}. [[left_calc]] Left {a} plus {db}, [[left]] {left}. [[right_calc]] Right {da} guna {db}, [[right]] {right}.",
              "[[two_digit]] Do digit! [[carry]] {carry} left mein bhejo. [[fixed]] Left {left_final}, right {right_final}. [[answer]] Answer {answer}!"],
}
RECAP = ["[[s1]] Yaad rakho. Ek: das se difference dekho. [[s2]] Do: left mein number plus difference.",
         "[[s3]] Teen: right mein difference ka guna. [[s4]] Chaar: right mein ek hi digit, baaki left mein."]
CTA = ["[[ask]] Tumhari baari! {a} guna {b} kitna? [[comment]] Comment mein answer likho, aur follow karo!",
       "[[ask]] Ek challenge! {a} guna {b} kitna hoga? [[comment]] Answer comment karo, aur follow karo!"]

LABELS = {"slow": "SLOW", "fast": "FASTER", "twist": "THE TWIST", "first": "THE FIRST QUESTION"}
NEEDED = {  # cues each scene needs (checked before anything is rendered)
    "hook": [], "rule": ["range", "diffs", "boxes", "seat"],
    "slow": ["intro", "diffs", "left_calc", "left", "right_calc", "right", "answer"],
    "fast": ["intro", "diffs", "left_calc", "left", "right_calc", "right", "answer"],
    "twist": ["intro", "diffs", "left_calc", "left", "right_calc", "right", "two_digit", "carry", "fixed", "answer"],
    "first": ["intro", "diffs", "left_calc", "left", "right_calc", "right", "two_digit", "carry", "fixed", "answer"],
    "recap": ["s1", "s2", "s3", "s4"], "cta": ["ask", "comment"]}

def build_storyboard(plan, rng, copy=None, examples=3):
    """Scenes -> beats -> tokens. `copy` (from Gemini) may supply hook text; everything numeric is generated here."""
    hook = (copy or {}).get("hook") or rng.choice(HOOK_TAILS)
    ex1, ex4, cta = plan["ex1"], plan["ex4"], plan["cta"]
    scenes = [
        dict(id="hook", kind="hook", pill="3 SECOND TRICK", plan=dict(a=ex4["a"], b=ex4["b"]),
             beats=[speak("{a} guna {b}. {hook}", a=ex4["a"], b=ex4["b"], hook=hook), speak(HOOK_2[0])]),
        dict(id="rule", kind="rule", pill="THE SEAT RULE", plan=dict(a=ex1["a"], b=ex1["b"], da=ex1["da"], db=ex1["db"]),
             beats=[speak(t, lo=11, hi=19) for t in RULE]),
    ]
    keys = ("ex1", "ex2", "ex3", "ex4") if examples >= 4 else ("ex1", "ex3", "ex4")      # 3 examples = ~75 s, 4 = ~85 s
    for n, key in enumerate(keys, 1):
        p = plan[key]
        scenes.append(dict(id=key, kind=p["pace"], pill=f"EXAMPLE {n} · {LABELS[p['pace']]}", plan=p,
                           beats=[speak(t, **p) for t in EX[p["pace"]]]))
    scenes.append(dict(id="recap", kind="recap", pill="YAAD RAKHO", plan={}, beats=[speak(t) for t in RECAP]))
    scenes.append(dict(id="cta", kind="cta", pill="YOUR TURN", plan=dict(a=cta["a"], b=cta["b"]),
                       beats=[speak(rng.choice(CTA), a=cta["a"], b=cta["b"])]))
    for sc in scenes:                                   # fail early if a line lost its cue
        have = {t["cue"] for b in sc["beats"] for t in b if t["cue"]}
        missing = [c for c in NEEDED[sc["kind"]] if c not in have]
        if missing:
            raise ValueError(f"scene {sc['id']} is missing cues {missing}")
    for sc in scenes:
        sc["beats"] = [dict(tokens=toks, text=spoken_text(toks)) for toks in sc["beats"]]
    return scenes
