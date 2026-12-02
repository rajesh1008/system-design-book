"""Differential and metamorphic testing of a refund-eligibility function.

Version 1 is the reference. Version 2 is a refactor with a planted bug at a boundary (a fare booked exactly
24 hours before departure). Differential testing runs both on the same generated inputs and reports
disagreements. Metamorphic tests check relations that must hold without knowing the right answer:
renaming the passenger or reordering optional fields must not change the decision.
"""
import random

def v1(req):
    if req["fare"] == "flex": return True
    if req["hours_before"] >= 24 and req["reason"] in ("schedule_change", "illness"): return True
    return req["reason"] == "schedule_change"

def v2(req):
    if req["fare"] == "flex": return True
    if req["hours_before"] > 24 and req["reason"] in ("schedule_change", "illness"): return True   # bug: > instead of >=
    return req["reason"] == "schedule_change"

def gen(rng):
    return {"fare": rng.choice(["flex", "saver", "basic"]), "hours_before": rng.choice(list(range(0, 73))),
            "reason": rng.choice(["schedule_change", "illness", "preference"]), "passenger": rng.choice(["Ada", "Ben", "Cy"])}

def differential(n=20_000, seed=109):
    rng = random.Random(seed); diffs = []
    for _ in range(n):
        r = gen(rng)
        if v1(r) != v2(r): diffs.append(r)
    return {"inputs": n, "disagreements": len(diffs), "example": diffs[0] if diffs else None,
            "all_at_24h_illness": all(d["hours_before"] == 24 and d["reason"] == "illness" for d in diffs)}

def metamorphic(fn, n=5_000, seed=113):
    rng = random.Random(seed); violations = 0
    for _ in range(n):
        r = gen(rng); r2 = dict(reversed(list(dict(r, passenger="Zed").items())))
        violations += fn(r) != fn(r2)
    return violations
