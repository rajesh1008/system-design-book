"""Progress reporting: ETA quantiles for a multi-step agent run, by Monte Carlo over step durations.

Steps are (name, median seconds, lognormal sigma, probability of a retry that repeats the step).
"""
import math, random

PLAN = [("read booking", 2, 0.3, 0.0), ("search options", 8, 0.6, 0.1), ("hold seat", 3, 0.4, 0.05),
        ("wait for approval", 90, 1.0, 0.0), ("ticket", 6, 0.5, 0.08), ("notify", 1, 0.2, 0.0)]

def sample(rng, plan):
    t = 0.0
    for _, med, sig, p_retry in plan:
        t += med * math.exp(rng.gauss(0, sig))
        while rng.random() < p_retry:
            t += med * math.exp(rng.gauss(0, sig))
    return t

def quantiles(plan=PLAN, n=20_000, seed=23, done=0):
    rng = random.Random(seed); xs = sorted(sample(rng, plan[done:]) for _ in range(n))
    q = lambda p: round(xs[int(p * (n - 1))], 1)
    return {"p50": q(0.5), "p90": q(0.9), "p99": q(0.99), "mean": round(sum(xs) / n, 1)}

def promise_kept(promise_q="p50", plan=PLAN, n=20_000, seed=29):
    """Share of runs finishing within the promised ETA."""
    target = quantiles(plan)[promise_q]
    rng = random.Random(seed)
    return round(sum(sample(rng, plan) <= target for _ in range(n)) / n, 3)
