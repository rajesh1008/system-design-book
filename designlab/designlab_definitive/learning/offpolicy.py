"""Offline vs online learning: evaluating a new routing policy from logs without deploying it.

Logged policy routes to the small model with probability 0.95 on easy and 0.8 on hard requests; success depends on difficulty and model. A candidate policy routes hard requests to the large
model. Naive offline estimate: average outcome over logged rows where the logged action matches the
candidate's action. Inverse propensity scoring (IPS) reweights those rows by 1 / P(logged action).
Ground truth is computed by simulating the candidate directly.
"""
import random

P_SUCCESS = {("small", "easy"): 0.95, ("small", "hard"): 0.55, ("large", "easy"): 0.97, ("large", "hard"): 0.85}

def env(rng):
    return "hard" if rng.random() < 0.3 else "easy"

def logging_policy(ctx, rng):
    # the deployed policy prefers the small model, a little less on hard traffic
    p = 0.95 if ctx == "easy" else 0.8
    a = "small" if rng.random() < p else "large"
    return a, (p if a == "small" else 1 - p)

def candidate(ctx):
    return "large" if ctx == "hard" else "small"

def evaluate(n=50_000, seed=71):
    rng = random.Random(seed); logs = []
    for _ in range(n):
        c = env(rng); a, prop = logging_policy(c, rng); r = 1 if rng.random() < P_SUCCESS[(a, c)] else 0
        logs.append((c, a, prop, r))
    logged_value = sum(r for *_, r in logs) / n
    match = [(c, a, p, r) for c, a, p, r in logs if a == candidate(c)]
    naive = sum(r for *_, r in match) / len(match)
    ips = sum(r / p for c, a, p, r in match) / n
    rng2 = random.Random(seed + 1); truth = 0
    for _ in range(n):
        c = env(rng2); truth += rng2.random() < P_SUCCESS[(candidate(c), c)]
    return {"logged_policy_value": round(logged_value, 4), "naive_offline_estimate": round(naive, 4),
            "ips_estimate": round(ips, 4), "candidate_true_value": round(truth / n, 4), "matched_rows": len(match)}
