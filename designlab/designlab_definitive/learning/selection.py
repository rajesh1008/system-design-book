"""Prompt and workflow optimization: the winner's curse, and a held-out promotion gate.

Twenty candidate prompts have true success rates near 0.80 (stated assumption). Each is scored on the same
dev set of 100 tasks; the best dev score is selected. Its dev score overstates its true rate; a fresh held-out
set does not. Repeated over many trials to show the bias.
"""
import random
from integration.migration import wilson

def trial(rng, k=20, n_dev=100, n_test=400):
    true = [0.80 + rng.uniform(-0.03, 0.03) for _ in range(k)]
    dev = [sum(rng.random() < p for _ in range(n_dev)) / n_dev for p in true]
    best = max(range(k), key=lambda i: dev[i])
    test = sum(rng.random() < true[best] for _ in range(n_test)) / n_test
    return dev[best], true[best], test, max(true)

def winners_curse(trials=500, seed=73):
    rng = random.Random(seed); rows = [trial(rng) for _ in range(trials)]
    m = lambda i: round(sum(r[i] for r in rows) / trials, 4)
    return {"mean_selected_dev_score": m(0), "mean_selected_true_rate": m(1), "mean_heldout_score": m(2), "mean_best_true_rate": m(3)}

def promotion_gate(base_ok, base_n, cand_ok, cand_n, safety_regressions, approved):
    """Promote only if: no safety-suite regression, candidate's Wilson lower bound >= baseline point estimate
    minus a 1-point non-inferiority margin, and a named approver signed."""
    lo = wilson(cand_ok, cand_n)[0]
    checks = {"safety": safety_regressions == 0, "non_inferior": lo >= base_ok / base_n - 0.01, "approved": bool(approved)}
    return all(checks.values()), checks

def gate_exhaustive():
    bad = n = 0
    for safety in (0, 1):
        for cand_ok in range(300, 401, 5):
            for approved in (False, True):
                n += 1; ok, c = promotion_gate(320, 400, cand_ok, 400, safety, approved)
                bad += ok and (safety or not approved or wilson(cand_ok, 400)[0] < 0.79)
    return n, bad
