"""Case study 9: distributed scientific research agents."""
import hashlib, json, math, random

# --- Many analyses, few true effects: naive thresholds against Benjamini-Hochberg ---------------------------
def p_two_sided(z):
    return math.erfc(abs(z) / math.sqrt(2))

def simulate_tests(m=200, true_effects=20, effect_z=3.0, seed=151):
    rng = random.Random(seed); out = []
    for i in range(m):
        real = i < true_effects
        z = rng.gauss(effect_z if real else 0.0, 1.0); out.append((p_two_sided(z), real))
    return out

def bh(pvals, q=0.10):
    m = len(pvals); order = sorted(range(m), key=lambda i: pvals[i]); k = 0
    for rank, i in enumerate(order, 1):
        if pvals[i] <= q * rank / m: k = rank
    return set(order[:k])

def discovery_study(trials=200, seed=157):
    rng = random.Random(seed); agg = {"naive": [0, 0, 0], "bonferroni": [0, 0, 0], "bh": [0, 0, 0]}  # true pos, false pos, any-false
    for t in range(trials):
        tests = simulate_tests(seed=rng.randint(0, 10**9)); p = [x[0] for x in tests]
        sel = {"naive": {i for i, v in enumerate(p) if v < 0.05},
               "bonferroni": {i for i, v in enumerate(p) if v < 0.05 / len(p)},
               "bh": bh(p, 0.10)}
        for k, s in sel.items():
            tp = sum(tests[i][1] for i in s); fp = len(s) - tp
            agg[k][0] += tp; agg[k][1] += fp; agg[k][2] += fp > 0
    return {k: {"mean_true_discoveries": round(a / trials, 2), "mean_false_discoveries": round(b / trials, 2),
                "false_discovery_proportion": round(b / max(1, a + b), 3)} for k, (a, b, c) in agg.items()}

# --- Content-addressed provenance -------------------------------------------------------------------------
def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]

def build_graph(dataset_version="v3", code="analysis@1.4.2", params=None, env="py3.12-numpy2.1"):
    params = params or {"alpha": 0.1, "seed": 7}
    raw = h({"dataset": "assay-plates", "version": dataset_version})
    clean = h({"step": "clean", "in": [raw], "code": "clean@2.0.0", "env": env})
    feats = h({"step": "features", "in": [clean], "code": "feat@1.1.0", "env": env})
    result = h({"step": "analysis", "in": [feats], "code": code, "params": params, "env": env})
    claim = h({"step": "claim", "in": [result], "text_id": "H-17"})
    return {"raw": raw, "clean": clean, "features": feats, "result": result, "claim": claim}

def provenance_demo():
    a = build_graph(); b = build_graph(); c = build_graph(dataset_version="v4"); d = build_graph(params={"alpha": 0.1, "seed": 8})
    changed = lambda x, y: sorted(k for k in x if x[k] != y[k])
    return {"identical_rerun_same_ids": a == b, "dataset_change_invalidates": changed(a, c), "seed_change_invalidates": changed(a, d)}

# --- Estimates ---------------------------------------------------------------------------------------------
ASSUME = {"labs": 12, "campaigns_per_lab_month": 4, "hypotheses_per_campaign": 50, "analyses_per_hypothesis": 6,
          "gpu_hours_per_analysis": 0.5, "gpu_hour_usd": 2.5, "llm_tokens_per_analysis": 60_000, "usd_per_million_tokens": 5.0,
          "wet_lab_share": 0.04, "wet_lab_usd": 1_800}

def estimates(a=ASSUME):
    hyp = a["labs"] * a["campaigns_per_lab_month"] * a["hypotheses_per_campaign"]; an = hyp * a["analyses_per_hypothesis"]
    gpu = an * a["gpu_hours_per_analysis"]; tok = an * a["llm_tokens_per_analysis"]; wet = round(hyp * a["wet_lab_share"])
    return {"hypotheses_per_month": hyp, "analyses_per_month": an, "gpu_hours_per_month": gpu, "gpu_usd": gpu * a["gpu_hour_usd"],
            "tokens_per_month": tok, "token_usd": round(tok / 1e6 * a["usd_per_million_tokens"]), "wet_lab_runs_per_month": wet,
            "wet_lab_usd": wet * a["wet_lab_usd"], "approvals_per_working_day": round(wet / 21, 1)}
