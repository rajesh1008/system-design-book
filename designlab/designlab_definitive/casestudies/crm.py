"""Case study 18: an enterprise CRM agent. Confidence threshold for handing off to humans against wrong resolutions,
and commitments (discounts, credits) with and without a policy check. Synthetic; seeded; standard library only."""
import random

def threshold(seed=1801, n=50000, thresholds=(0.5, 0.7, 0.85)):
    """Each conversation has a true resolvability; the agent's confidence is a noisy, slightly overconfident
    signal of being right (assumed). Below the threshold the agent hands off."""
    out = {}
    for t in thresholds:
        rng = random.Random(seed); auto = wrong = 0
        for _ in range(n):
            p_right = rng.betavariate(6, 2)                       # mean 0.75
            conf = min(1.0, max(0.0, p_right + 0.05 + rng.gauss(0, 0.1)))
            if conf >= t:
                auto += 1; wrong += rng.random() > p_right
        out[f"threshold {t}"] = {"contained_share": round(auto / n, 4), "wrong_resolution_share_of_contained": round(wrong / max(auto, 1), 4),
                                 "handoffs_per_1000": round(1000 * (n - auto) / n)}
    return out

def commitments(seed=1802, n=50000, p_request=0.12, cap=0.15):
    """Customers ask for a discount or credit; the agent proposes an amount (share of order value). Without a policy
    check, it exceeds the cap 9% of the time (assumed). With the check, over-cap proposals are refused and
    escalated, and nothing over the cap is granted automatically."""
    rng = random.Random(seed); req = over = leak = esc = 0
    for _ in range(n):
        if rng.random() < p_request:
            req += 1; order = rng.lognormvariate(4.5, 0.6)
            prop = cap * rng.uniform(0.2, 1.0) if rng.random() > 0.09 else cap * rng.uniform(1.1, 3.0)
            if prop > cap: over += 1; leak += (prop - cap) * order; esc += 1
    return {"requests": req, "over_cap_proposals": over, "leakage_usd_without_check": round(leak), "leakage_usd_with_check": 0,
            "escalated_with_check": esc}

def experiment():
    return {"threshold": threshold(), "commitments": commitments()}
