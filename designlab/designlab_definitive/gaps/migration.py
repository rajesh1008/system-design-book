"""Chapter 17 gap lab: recorded-output replay, and migration between model providers.
Synthetic; seeded; standard library only. Provider behaviour and quality figures are assumptions in ASSUME."""
import hashlib, json, random

# ---------- recorded-output replay ----------
def key(req):  # cassette key: canonical JSON of the request that reaches the provider
    return hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:16]

def live_model(req, rng, p_variant=0.06):
    """A stochastic model: usually returns the expected tool call, sometimes an equivalent paraphrase
    that a strict test treats as different (assumed 6% per call)."""
    base = {"tool": "refund", "args": {"order": req["order"], "amount": req["amount"]}}
    if rng.random() < p_variant: base["note"] = "Processing your refund now."
    return base

def harness(req, model, bug=False):
    out = model(req); amt = out["args"]["amount"]
    if bug: amt = round(amt * 1.1, 2)   # an injected harness regression
    return {"tool": out["tool"], "amount": amt}

def replay_study(n_tests=200, runs=20, seed=1717):
    rng = random.Random(seed); reqs = [{"order": f"o{i}", "amount": round(10 + i * 0.37, 2), "prompt_v": 3} for i in range(n_tests)]
    cassette = {key(r): live_model(r, random.Random(i)) for i, r in enumerate(reqs)}
    def strict_ok(r, got, raw): return got == {"tool": "refund", "amount": r["amount"]} and "note" not in raw
    live_flaky = 0
    for _ in range(runs):
        fails = 0
        for r in reqs:
            raw = live_model(r, rng); got = harness(r, lambda q: raw)
            fails += not strict_ok(r, got, raw)
        live_flaky += fails > 0
    rep_sets = {tuple(i for i, r in enumerate(reqs) if not strict_ok(r, harness(r, lambda q: cassette[key(q)]), cassette[key(r)])) for _ in range(runs)}
    rep_fail = len(next(iter(rep_sets)))
    bug_live = sum(harness(r, lambda q: live_model(q, rng), bug=True)["amount"] != r["amount"] for r in reqs)
    bug_rep = sum(harness(r, lambda q: cassette[key(q)], bug=True)["amount"] != r["amount"] for r in reqs)
    edited = [dict(r, prompt_v=4) if i % 4 == 0 else r for i, r in enumerate(reqs)]
    hits = sum(key(r) in cassette for r in edited)
    return {"tests": n_tests, "live_runs_with_any_strict_failure_of_20": live_flaky,
            "replay_failures_per_run": rep_fail, "distinct_replay_failure_sets_over_20_runs": len(rep_sets),
            "injected_bug_detected_live": bug_live, "injected_bug_detected_replay": bug_rep,
            "cassette_hit_rate_after_editing_25pct_of_prompts": round(hits / n_tests, 3)}

# ---------- provider migration ----------
CATS = {"routing": 0.35, "extraction": 0.25, "drafting": 0.25, "planning": 0.15}
QUALITY = {"A": {"routing": 0.94, "extraction": 0.93, "drafting": 0.88, "planning": 0.80},
           "B": {"routing": 0.96, "extraction": 0.86, "drafting": 0.93, "planning": 0.85}}
FEATURES = {"parallel tool calls": (True, True), "strict JSON schema": (True, False), "enum constraints": (True, True),
            "nested objects depth > 3": (True, False), "streaming tool arguments": (True, True), "system prompt role": (True, True),
            "tool choice = required": (True, True), "image input": (True, True), "max output tokens >= 8k": (True, True),
            "logprobs": (True, False), "seed parameter": (True, True), "stop sequences > 4": (True, False)}

def shadow(n=4000, seed=1718):
    rng = random.Random(seed); per = {c: [0, 0, 0] for c in CATS}
    for _ in range(n):
        c = rng.choices(list(CATS), weights=list(CATS.values()))[0]
        a = rng.random() < QUALITY["A"][c]; b = rng.random() < QUALITY["B"][c]; per[c][0] += 1; per[c][1] += a; per[c][2] += b
    tot = [sum(v[i] for v in per.values()) for i in range(3)]
    out = {"overall": {"n": tot[0], "A": round(tot[1] / tot[0], 4), "B": round(tot[2] / tot[0], 4)}}
    for c, (k, a, b) in per.items():
        se = ((a / k * (1 - a / k) + b / k * (1 - b / k)) / k) ** 0.5
        out[c] = {"n": k, "A": round(a / k, 4), "B": round(b / k, 4), "diff": round((b - a) / k, 4), "regression_beyond_2se": (b - a) / k < -2 * se}
    return out

def conformance():
    gaps = [f for f, (a, b) in FEATURES.items() if a and not b]
    return {"features_tested": len(FEATURES), "unsupported_on_B": gaps}

def experiment():
    return {"replay": replay_study(), "shadow_eval": shadow(), "adapter_conformance": conformance()}
