"""Chapter 7 gap lab: tail latency and amplification (fan-out, sequential chains, hedging) and
operations research for constrained allocation (multiple-choice knapsack by dynamic programming).
Synthetic; seeded; standard library only. Latency distribution and model prices are assumptions."""
import math, random

def lat(rng):  # one backend call: lognormal, median 100 ms, p99 about 400 ms (assumed)
    return 100 * math.exp(rng.gauss(0, 0.6))

def pct(v, q): v = sorted(v); return v[min(len(v) - 1, int(q * len(v)))]

def fanout(ns=(1, 10, 50, 100), n=20000, seed=707):
    rng = random.Random(seed); single = [lat(rng) for _ in range(n)]; p99 = pct(single, 0.99); out = {"single_call_p99_ms": round(p99, 1)}
    for k in ns:
        req = [max(lat(rng) for _ in range(k)) for _ in range(n // 4)]
        out[f"fan-out {k}"] = {"p50_ms": round(pct(req, 0.5), 1), "p99_ms": round(pct(req, 0.99), 1),
                               "share_slower_than_single_p99": round(sum(r > p99 for r in req) / len(req), 3), "theory_1_minus_0.99^k": round(1 - 0.99 ** k, 3)}
    return out

def chain(steps=8, n=20000, seed=708):
    """An agent loop of sequential model calls: the p99 of the sum is far below the sum of the p99s."""
    rng = random.Random(seed); tot = [sum(lat(rng) * 8 for _ in range(steps)) for _ in range(n)]   # a model call ~ 8x a backend call
    one = [lat(rng) * 8 for _ in range(n)]
    return {"steps": steps, "p99_of_sum_ms": round(pct(tot, 0.99)), "sum_of_p99s_ms": round(steps * pct(one, 0.99)), "p50_of_sum_ms": round(pct(tot, 0.5))}

def hedged(k=50, n=5000, seed=709, hedge_at_q=0.95):
    rng = random.Random(seed); calib = sorted(lat(rng) for _ in range(20000)); t = calib[int(hedge_at_q * len(calib))]
    plain, hed, extra = [], [], 0
    for _ in range(n):
        a = [lat(rng) for _ in range(k)]; plain.append(max(a)); b = []
        for x in a:
            if x > t: extra += 1; b.append(min(x, t + lat(rng)))
            else: b.append(x)
        hed.append(max(b))
    return {"fan_out": k, "hedge_after_ms": round(t, 1), "p99_plain_ms": round(pct(plain, 0.99), 1), "p99_hedged_ms": round(pct(hed, 0.99), 1),
            "extra_calls_share": round(extra / (n * k), 4)}

# ---------- constrained allocation ----------
MODELS = {"small": (0.002, {"faq": 0.90, "extract": 0.80, "reason": 0.55}), "medium": (0.010, {"faq": 0.94, "extract": 0.92, "reason": 0.75}),
          "large": (0.060, {"faq": 0.95, "extract": 0.95, "reason": 0.90})}
CLASSES = {"faq": 60000, "extract": 25000, "reason": 15000}   # daily volume (assumed)

def allocate(budget_usd):
    """Choose one model per class to maximise expected successes within a daily budget (exact DP over $1 steps)."""
    opts = {c: [(m, round(v * MODELS[m][0]), v * MODELS[m][1][c]) for m in MODELS] for c, v in CLASSES.items()}
    B = int(budget_usd); best = {0: (0.0, {})}
    for c, choices in opts.items():
        nxt = {}
        for spent, (val, pick) in best.items():
            for m, cost, gain in choices:
                s = spent + cost
                if s <= B and (s not in nxt or nxt[s][0] < val + gain): nxt[s] = (val + gain, dict(pick, **{c: m}))
        best = nxt
    if not best: return None
    s, (v, pick) = max(best.items(), key=lambda kv: kv[1][0])
    return {"plan": pick, "cost": s, "expected_successes": round(v), "success_rate": round(v / sum(CLASSES.values()), 4)}

def greedy(budget_usd):
    """A common heuristic: everything on the medium model, upgrade classes in volume order while money lasts."""
    pick = {c: "medium" for c in CLASSES}; cost = lambda p: sum(round(CLASSES[c] * MODELS[m][0]) for c, m in p.items())
    if cost(pick) > budget_usd: pick = {c: "small" for c in CLASSES}
    for c in sorted(CLASSES, key=lambda c: -CLASSES[c]):
        trial = dict(pick, **{c: "large"})
        if cost(trial) <= budget_usd: pick = trial
    v = sum(CLASSES[c] * MODELS[m][1][c] for c, m in pick.items())
    return {"plan": pick, "cost": cost(pick), "expected_successes": round(v), "success_rate": round(v / sum(CLASSES.values()), 4)}

def experiment():
    return {"fanout": fanout(), "chain": chain(), "hedging": hedged(),
            "allocation": {str(b): {"optimal": allocate(b), "heuristic": greedy(b)} for b in (400, 700, 1200, 2500)}}
