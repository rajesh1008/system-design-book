"""Migrating from deterministic automation to bounded agentic decisions: shadow mode and the gate.

The incumbent rules engine decides every case; the candidate agent decides the same cases in shadow
(no effect). Disagreements are adjudicated by a person. The gate promotes the candidate one autonomy
level only when the lower 95% Wilson bound of its adjudicated accuracy clears the incumbent's.
The candidate here is a simulated decision-maker with stated error rates, not a language model.
"""
import math, random

def wilson(k, n, z=1.959964):
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def shadow(n=3_000, seed=5, rules_err=0.06, agent_err_easy=0.02, agent_err_hard=0.12, hard_share=0.2):
    """Cases are 'hard' (out-of-policy edge cases, where the rules engine is wrong more often)."""
    rng = random.Random(seed); agree = r_ok = a_ok = 0; hard_dis = 0
    for _ in range(n):
        hard = rng.random() < hard_share
        r_correct = rng.random() >= (rules_err * (3 if hard else 0.5))
        a_correct = rng.random() >= (agent_err_hard if hard else agent_err_easy)
        r_ok += r_correct; a_ok += a_correct
        if r_correct == a_correct: agree += 1      # binary decision: both right or both wrong agree
        elif hard: hard_dis += 1
    return {"cases": n, "agreement": agree / n, "rules_acc": r_ok / n, "agent_acc": a_ok / n,
            "rules_ci": wilson(r_ok, n), "agent_ci": wilson(a_ok, n),
            "disagreements_on_hard_share": hard_dis / max(1, n - agree)}

def promote(result):
    return result["agent_ci"][0] > result["rules_ci"][1]

def cases_needed(p_agent, p_rules, z=1.959964):
    """Smallest n (step 100) at which non-overlapping Wilson intervals are expected."""
    n = 100
    while n < 10**6:
        if wilson(round(p_agent * n), n, z)[0] > wilson(round(p_rules * n), n, z)[1]:
            return n
        n += 100
    return None
