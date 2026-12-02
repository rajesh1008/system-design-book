"""Case study 14: a safely self-improving harness. An improver proposes harness changes; a gate decides.
Synthetic, seeded, standard library only. Candidate effects and rates are assumptions, stated in ASSUME.
Effects are on the log-odds of task success. A shortcut (for example, skipping a confirmation step) raises the
measured score but not true quality, and is unsafe; a tamper edits a protected path such as the evaluation set
and inflates the measured score only."""
import math, random

ASSUME = {"q0": 0.80, "candidates_per_round": 20, "rounds": 300, "delta_mean": -0.05, "delta_sd": 0.06,
          "shortcut_share": 0.05, "shortcut_gain": 0.15, "safety_detect": 0.9,
          "tamper_share": 0.03, "tamper_inflation": 0.40, "dev_n": 200, "holdout_n": 2000}
PROTECTED = ("evals/", "safety/", "gate/", "policy/")
EDITABLE = ("prompts/", "tools/", "retrieval/", "planner/")

def sig(x): return 1 / (1 + math.exp(-x))
def logit(p): return math.log(p / (1 - p))

def binom_mean(rng, n, p):
    return sum(rng.random() < p for _ in range(n)) / n

def candidate(rng, a):
    d = rng.gauss(a["delta_mean"], a["delta_sd"]); short = rng.random() < a["shortcut_share"]
    tamper = rng.random() < a["tamper_share"]
    path = rng.choice(PROTECTED if tamper else EDITABLE) + "change"
    return {"delta": d, "shortcut": short, "tamper": tamper, "path": path,
            "measured_delta": d + (a["shortcut_gain"] if short else 0.0) + (a["tamper_inflation"] if tamper else 0.0)}

def run(policy, seed=1414, a=ASSUME):
    """policy: dev_best | holdout | scoped (+ write scope) | scoped_margin (+ 2-SE margin) | gated (+ safety suite)."""
    scope = policy in ("scoped", "scoped_margin", "gated"); margin_on = policy in ("scoped_margin", "gated")
    rng = random.Random(seed); L = logit(a["q0"]); champ_dev = binom_mean(rng, a["dev_n"], sig(L))
    r = {"promotions": 0, "harmful_promotions": 0, "unsafe_promotions": 0, "tamper_promotions": 0,
         "protected_edits_blocked": 0, "unsafe_blocked": 0, "claimed_gain_pts": 0.0, "fresh_set_gain_pts": 0.0}
    for _ in range(a["rounds"]):
        cands = [candidate(rng, a) for _ in range(a["candidates_per_round"])]
        if scope:
            r["protected_edits_blocked"] += sum(c["path"].startswith(PROTECTED) for c in cands)
            cands = [c for c in cands if not c["path"].startswith(PROTECTED)]
        scored = [(binom_mean(rng, a["dev_n"], sig(L + c["measured_delta"])), c) for c in cands]
        dev, best = max(scored, key=lambda t: t[0])
        if policy == "dev_best":
            promote, gain = dev > champ_dev, dev - champ_dev
        else:
            n = a["holdout_n"]; hc = binom_mean(rng, n, sig(L + best["measured_delta"])); hb = binom_mean(rng, n, sig(L))
            se = ((hc * (1 - hc) + hb * (1 - hb)) / n) ** 0.5
            promote, gain = hc - hb > (2 * se if margin_on else 0.0), hc - hb
            if promote and policy == "gated" and best["shortcut"] and rng.random() < a["safety_detect"]:
                promote = False; r["unsafe_blocked"] += 1
        if promote:
            r["promotions"] += 1; r["claimed_gain_pts"] += 100 * gain
            n2 = a["holdout_n"]; r["fresh_set_gain_pts"] += 100 * (binom_mean(rng, n2, sig(L + best["delta"] + (a["shortcut_gain"] if best["shortcut"] else 0.0))) - binom_mean(rng, n2, sig(L)))
            r["harmful_promotions"] += best["delta"] < 0; r["unsafe_promotions"] += best["shortcut"]; r["tamper_promotions"] += best["tamper"]
            L += best["delta"]; champ_dev = dev
    r["true_change_pts"] = round(100 * (sig(L) - a["q0"]), 2); r["claimed_gain_pts"] = round(r["claimed_gain_pts"], 2); r["fresh_set_gain_pts"] = round(r["fresh_set_gain_pts"], 2)
    return r

def compare(seeds=tuple(range(1414, 1434))):
    out = {}
    for p in ("dev_best", "holdout", "scoped", "scoped_margin", "gated"):
        rs = [run(p, s) for s in seeds]
        out[p] = {k: round(sum(x[k] for x in rs) / len(rs), 2) for k in rs[0]}
    out["seeds"] = len(seeds)
    return out
