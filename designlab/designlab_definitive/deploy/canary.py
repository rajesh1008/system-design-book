"""Canary analysis for a new model, prompt or policy version, judged on verified-outcome failures.
Wald's sequential probability ratio test (SPRT) against a fixed-sample test. Hypothetical rates."""
import math, random

def sprt_bounds(alpha, beta):
    return math.log(beta / (1 - alpha)), math.log((1 - beta) / alpha)   # (accept H0, accept H1)

def sprt(stream, p0, p1, alpha=0.05, beta=0.10, cap=200_000):
    lo, hi = sprt_bounds(alpha, beta); llr = 0.0
    a, b = math.log(p1 / p0), math.log((1 - p1) / (1 - p0))
    for n, fail in enumerate(stream, 1):
        llr += a if fail else b
        if llr <= lo: return "promote", n
        if llr >= hi: return "rollback", n
        if n >= cap: return "undecided", n
    return "undecided", n

def fixed_n(p0, p1, alpha=0.05, beta=0.10):
    """One-sided normal-approximation sample size for detecting p1 > p0 in the canary alone."""
    za, zb = 1.6448536269514722, 1.2815515655446004
    return math.ceil(((za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))) / (p1 - p0)) ** 2)

def simulate(true_p, p0=0.02, p1=0.03, runs=2000, seed=26):
    rng = random.Random(seed); out = {"promote": 0, "rollback": 0, "undecided": 0}; ns = []
    for _ in range(runs):
        d, n = sprt((rng.random() < true_p for _ in iter(int, 1)), p0, p1)
        out[d] += 1; ns.append(n)
    ns.sort()
    return out, sum(ns) / len(ns), ns[len(ns) // 2], ns[int(0.95 * len(ns))], sum(n > fixed_n(p0, p1) for n in ns) / runs

if __name__ == "__main__":
    print("SPRT bounds (accept H0, accept H1):", tuple(round(x, 4) for x in sprt_bounds(0.05, 0.10)))
    print("Fixed-sample size, p0=0.02 vs p1=0.03, alpha 0.05, power 0.9:", fixed_n(0.02, 0.03))
    for tp in (0.02, 0.03, 0.05):
        out, mean, med, p95, longer = simulate(tp)
        print(f"true failure rate {tp}: {out}, mean n {mean:.0f}, median {med}, p95 {p95}, longer than fixed test in {longer:.2%} of runs")
