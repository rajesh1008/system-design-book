"""Automation bias in review, as a model with stated parameters (not measured human data).

A reviewer sees N agent proposals with error rate e. With probability d the reviewer actually examines
a proposal; an examined wrong proposal is caught with probability q. Complacency is modelled as
d falling with the reviewer's recent experience of correct proposals: d = d0 * exp(-k * streak_fraction).
Catch trials (known-wrong proposals seeded at rate s) measure vigilance and reset the streak when caught.
"""
import math, random

def run(n=20_000, e=0.02, d0=0.9, q=0.85, k=2.0, seed=19, catch_rate=0.0, show_reco=True):
    rng = random.Random(seed); streak = 0; window = 50
    missed = real_errors = catches_seeded = caught_seeded = reviewed = 0
    for _ in range(n):
        seeded = rng.random() < catch_rate
        wrong = seeded or rng.random() < e
        frac = min(streak, window) / window
        d = d0 * math.exp(-k * frac) if show_reco else d0     # without a recommendation the reviewer must decide
        examined = rng.random() < d
        reviewed += examined
        caught = wrong and examined and rng.random() < q
        if seeded:
            catches_seeded += 1; caught_seeded += caught
            if caught: streak = 0
            continue
        if wrong:
            real_errors += 1; missed += not caught
            if caught: streak = 0
        else:
            streak += 1
    return {"real_errors": real_errors, "missed": missed, "miss_rate": round(missed / max(1, real_errors), 3),
            "examined_share": round(reviewed / n, 3),
            "seeded": catches_seeded, "seeded_caught_share": round(caught_seeded / max(1, catches_seeded), 3)}
