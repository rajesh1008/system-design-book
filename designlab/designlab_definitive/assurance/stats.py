"""Bayesian comparison, sequential testing, peeking, rare-event bounds and importance sampling."""
import math, random

def beta_compare(a_ok, a_n, b_ok, b_n, draws=100_000, seed=127):
    """P(rate_B > rate_A) under uniform Beta(1,1) priors, by Monte Carlo from the posteriors."""
    rng = random.Random(seed); wins = 0
    for _ in range(draws):
        wins += rng.betavariate(1 + b_ok, 1 + b_n - b_ok) > rng.betavariate(1 + a_ok, 1 + a_n - a_ok)
    return round(wins / draws, 4)

def beta_interval(ok, n, draws=100_000, seed=131):
    rng = random.Random(seed); xs = sorted(rng.betavariate(1 + ok, 1 + n - ok) for _ in range(draws))
    return round(xs[int(0.025 * draws)], 4), round(xs[int(0.975 * draws)], 4)

def sprt(p_true, p0=0.90, p1=0.95, alpha=0.05, beta=0.05, rng=None, max_n=10_000):
    """Wald's SPRT for H0: p = p0 against H1: p = p1. Returns (decision, n)."""
    A, B = math.log((1 - beta) / alpha), math.log(beta / (1 - alpha)); llr = 0.0
    for n in range(1, max_n + 1):
        x = rng.random() < p_true
        llr += math.log(p1 / p0) if x else math.log((1 - p1) / (1 - p0))
        if llr >= A: return "accept_H1", n
        if llr <= B: return "accept_H0", n
    return "undecided", max_n

def sprt_study(trials=2_000, seed=137):
    rng = random.Random(seed); out = {}
    for p in (0.90, 0.95):
        res = [sprt(p, rng=rng) for _ in range(trials)]
        out[f"true_p={p}"] = {"accept_H1_share": round(sum(d == "accept_H1" for d, _ in res) / trials, 4),
                              "mean_n": round(sum(n for _, n in res) / trials, 1), "max_n": max(n for _, n in res)}
    return out

def fixed_n(p0=0.90, p1=0.95, z_a=1.645, z_b=1.645):
    """One-sided fixed-sample size for the same error rates (normal approximation)."""
    num = z_a * math.sqrt(p0 * (1 - p0)) + z_b * math.sqrt(p1 * (1 - p1))
    return math.ceil((num / (p1 - p0)) ** 2)

def peeking(trials=2_000, n_max=1_000, look_every=50, seed=139):
    """Both arms truly 0.90. Test after every `look_every` samples with a two-proportion z-test at 0.05;
    stop at the first 'significant' look. Returns the false positive rate with and without peeking."""
    rng = random.Random(seed); fp_peek = fp_once = 0
    for _ in range(trials):
        a = b = 0; flagged = False
        for n in range(1, n_max + 1):
            a += rng.random() < 0.9; b += rng.random() < 0.9
            if n % look_every == 0:
                p = (a + b) / (2 * n); se = math.sqrt(2 * p * (1 - p) / n) or 1e-9
                if abs(a / n - b / n) / se > 1.96: flagged = True
                if n == n_max and abs(a / n - b / n) / se > 1.96: fp_once += 1
        fp_peek += flagged
    return {"false_positive_with_peeking": round(fp_peek / trials, 4), "false_positive_single_look": round(fp_once / trials, 4)}

def zero_failure_upper(n, conf=0.95):
    """Exact one-sided upper bound when 0 failures are seen in n trials: 1 - (1-conf)^(1/n) (about 3/n)."""
    return 1 - (1 - conf) ** (1 / n)

def rare_event(n=20_000, seed=149):
    """P(failure) where failure needs three rare conditions at once: x1 > 3, x2 > 3 (standard normals) and a
    5% flag. True value = (1 - Phi(3))^2 * 0.05. Naive Monte Carlo against importance sampling that shifts the
    normals' means to 3 and reweights by the likelihood ratio."""
    phi_tail = 0.5 * math.erfc(3 / math.sqrt(2)); truth = phi_tail ** 2 * 0.05
    rng = random.Random(seed); naive = 0
    for _ in range(n):
        naive += rng.gauss(0, 1) > 3 and rng.gauss(0, 1) > 3 and rng.random() < 0.05
    rng = random.Random(seed + 1); ws = []
    for _ in range(n):
        x1, x2 = rng.gauss(3, 1), rng.gauss(3, 1)
        w = math.exp(-3 * x1 + 4.5) * math.exp(-3 * x2 + 4.5)           # N(0,1)/N(3,1) density ratio
        ws.append(w if (x1 > 3 and x2 > 3 and rng.random() < 0.05) else 0.0)
    m = sum(ws) / n; sd = math.sqrt(sum((w - m) ** 2 for w in ws) / (n - 1)) / math.sqrt(n)
    return {"true_probability": truth, "naive_estimate": naive / n, "naive_hits": naive,
            "is_estimate": m, "is_std_error": sd, "is_relative_error": round(abs(m - truth) / truth, 3)}
