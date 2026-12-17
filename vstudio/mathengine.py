"""Deterministic maths for the 'base trick' videos. Every number that appears in a video comes from here,
and every result is asserted against plain multiplication - a wrong answer cannot be rendered."""
import itertools

def base_trick(a, b, base=10):
    """Both numbers above `base` (e.g. 12 x 13 with base 10). Returns all steps."""
    zeros = len(str(base)) - 1                         # seats in the right box
    da, db = a - base, b - base
    if da <= 0 or db <= 0:
        raise ValueError("both numbers must be above the base")
    left = a + db                                      # left box: one number + the other's difference
    right = da * db                                    # right box: product of the differences
    carry, right_final = divmod(right, 10 ** zeros)    # the right box has only `zeros` seats
    left_final = left + carry
    answer = left_final * 10 ** zeros + right_final
    assert answer == a * b, (a, b, answer)
    return dict(a=a, b=b, base=base, zeros=zeros, da=da, db=db, left=left, right=right, carry=carry,
                left_final=left_final, right_final=right_final, answer=answer, has_carry=carry > 0)

def _candidates(pred, lo=11, hi=19):
    return [(a, b) for a, b in itertools.product(range(lo, hi + 1), repeat=2) if a != b and pred(a - 10, b - 10)]

# (key, pace, rule for the pair) - ordered the way the video teaches
RULES = [
    ("ex1", "slow",  lambda da, db: da * db <= 9 and min(da, db) >= 2),            # no carry, easy
    ("ex2", "fast",  lambda da, db: da * db <= 9 and min(da, db) == 1 and max(da, db) >= 2),   # x1 shortcut, no carry
    ("ex3", "twist", lambda da, db: 10 <= da * db <= 39 and (da * db) % 10 != 0),                          # carry of 1-3
    ("ex4", "first", lambda da, db: da * db >= 40 and (da * db) % 10 != 0),                                # carry of 4-7: the big one
    ("cta", "ask",   lambda da, db: 20 <= da * db <= 54 and (da * db) % 10 != 0),                          # the viewer's challenge
]

def plan_examples(rng, avoid=()):
    """4 solved examples + 1 challenge, all different pairs. `avoid` = pairs used in earlier videos (frozensets)."""
    chosen, used = {}, set(avoid)
    for key, pace, rule in RULES:
        pool = [p for p in _candidates(rule) if frozenset(p) not in used and frozenset(p) not in {frozenset(c) for c in chosen.values()}]
        if not pool:                                    # history used up: allow repeats of older pairs
            pool = [p for p in _candidates(rule) if frozenset(p) not in {frozenset(c) for c in chosen.values()}]
        chosen[key] = rng.choice(pool)
    plan = {k: base_trick(*chosen[k]) for k in chosen}
    for (key, pace, _) in RULES:
        plan[key]["pace"] = pace
    return plan

def pairs_in(text):
    """Pairs like 12x13 found in an old fingerprint string."""
    import re
    return {frozenset((int(a), int(b))) for a, b in re.findall(r"(\d+)x(\d+)", text or "")}
