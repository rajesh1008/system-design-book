"""Voice turn latency budgets by Monte Carlo: cascaded pipeline against speech-to-speech.
All component distributions are hypothetical teaching values (lognormal: median ms, sigma)."""
import math, random

CASCADE = {"endpoint silence": (500, 0.0), "ASR final": (150, 0.4), "model first token": (350, 0.5),
           "TTS first audio": (120, 0.4), "network both ways": (80, 0.5), "jitter buffer": (40, 0.2)}
S2S = {"endpoint silence": (500, 0.0), "model first audio": (450, 0.5), "network both ways": (80, 0.5), "jitter buffer": (40, 0.2)}

def simulate(parts, n=20_000, seed=41):
    rng = random.Random(seed); xs = []
    for _ in range(n):
        xs.append(sum(m * math.exp(rng.gauss(0, s)) for m, s in parts.values()))
    xs.sort(); q = lambda p: round(xs[int(p * (n - 1))])
    return {"p50": q(.5), "p95": q(.95), "p99": q(.99)}

def p95_share(parts, n=20_000, seed=43):
    """Each component's mean share of total latency in the slowest 5% of turns."""
    rng = random.Random(seed); rows = []
    for _ in range(n):
        r = {k: m * math.exp(rng.gauss(0, s)) for k, (m, s) in parts.items()}; rows.append((sum(r.values()), r))
    rows.sort(key=lambda t: t[0]); tail = rows[int(.95 * n):]
    tot = sum(t for t, _ in tail)
    return {k: round(sum(r[k] for _, r in tail) / tot, 3) for k in parts}
