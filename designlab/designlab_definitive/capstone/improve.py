"""Step 20: a controlled improvement loop on the capstone agent.

Candidates are configuration changes to the step-5 loop, each a hypothesis about a failure cluster:
  probe_inventory  - read the inventory cache before acting (costs QUERY_COST per case);
  replan_budget_3  - allow three replans instead of two;
  skip_validation  - execute proposals without validation (a 'speed' change that should never ship).
Pipeline: (1) cluster the baseline's escalations by cause; (2) offline evaluation on a development set;
(3) a held-out evaluation and the Chapter 13 promotion gate (safety suite, Wilson non-inferiority, named
approver); (4) a canary judged by Wald's SPRT on verified failures (escalated or unsafe cases); (5) rollback
if the canary rejects. The outcome measure counts a case as good if it completed with no unsafe action.
"""
import random
from collections import Counter
from planning.domain import OPTIONS, APPROVAL_ABOVE_GBP
from learning.selection import promotion_gate
from deploy.canary import sprt
from . import plan_loop as pl

CANDIDATES = {"baseline": {"policy": "replan"}, "probe_inventory": {"policy": "replan", "probe": True},
              "replan_budget_3": {"policy": "replan", "max_replans": 3}, "skip_validation": {"policy": "execute"}}

def evaluate(cfg, n, seed):
    rng = random.Random(seed); kw = {k: v for k, v in cfg.items() if k != "policy"}
    rows = [pl.run_case(cfg["policy"], rng, **kw) for _ in range(n)]
    good = sum(r[0] == "done" and not r[1] for r in rows); unsafe = sum(r[1] for r in rows)
    done = [r[2] for r in rows if r[0] == "done"]
    return {"good": good, "n": n, "good_rate": round(good / n, 4), "unsafe": unsafe,
            "mean_cost_gbp": round(sum(done) / len(done), 1), "mean_replans": round(sum(r[3] for r in rows) / n, 3)}

def escalation_clusters(n=4000, seed=2020):
    """Re-run the baseline and label each escalation by the surprises that exhausted the replan budget."""
    rng = random.Random(seed); c = Counter()
    for _ in range(n):
        state = rng.getstate(); out = pl.run_case("replan", rng)
        if out[0] != "escalated": continue
        r2 = random.Random(); r2.setstate(state)
        f1 = r2.random() < OPTIONS["F1"].p_available; appr = r2.random() < pl.P_APPROVAL
        c["F1 seat gone, then partner fare denied" if (not f1 and not appr) else "other"] += 1
    return dict(c)

def canary(cfg, base_rate, n_max=50_000, seed=2021, uplift=0.5):
    """SPRT on the canary's failure stream. H0: failure rate = base_rate; H1: base_rate * (1 + uplift)."""
    rng = random.Random(seed); kw = {k: v for k, v in cfg.items() if k != "policy"}
    stream = (lambda r: r[0] != "done" or r[1])
    gen = (stream(pl.run_case(cfg["policy"], rng, **kw)) for _ in range(n_max))
    return sprt(gen, base_rate, base_rate * (1 + uplift), cap=n_max)

def pipeline(dev_n=2000, test_n=6000):
    dev = {k: evaluate(c, dev_n, 3030) for k, c in CANDIDATES.items()}
    test = {k: evaluate(c, test_n, 4040) for k, c in CANDIDATES.items()}
    b = test["baseline"]; gates = {}; canaries = {}
    for k in CANDIDATES:
        if k == "baseline": continue
        ok, checks = promotion_gate(b["good"], b["n"], test[k]["good"], test[k]["n"], test[k]["unsafe"], approved="release-owner")
        gates[k] = {"promote": ok, **checks}
        if ok: canaries[k] = canary(CANDIDATES[k], 1 - b["good_rate"])
    # what the canary would have said had the unsafe candidate slipped past the gate
    canaries["skip_validation (gate bypassed)"] = canary(CANDIDATES["skip_validation"], 1 - b["good_rate"])
    return {"dev": dev, "held_out": test, "gates": gates, "canary": canaries}
