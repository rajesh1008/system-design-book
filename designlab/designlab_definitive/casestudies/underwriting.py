"""Case study 10: an AI credit underwriting system. Synthetic applicants, seeded, standard library only.
The data-generating process is an assumption chosen to show one failure: historical labels that carry bias
toward a group, and a feature (an area code) that stands in for the group."""
import math, random

FEATURES_ALL = ["dti", "delinq", "history_years", "log_income", "area_b"]
FEATURES_FAIR = ["dti", "delinq", "history_years", "log_income"]
NAMES = {"dti": "debt-to-income ratio too high", "delinq": "number of recent delinquencies",
         "history_years": "length of credit history too short", "log_income": "income insufficient for amount requested",
         "area_b": "area code"}

def applicants(n=20_000, seed=1010, label_bias=0.06):
    rng = random.Random(seed); rows = []
    for _ in range(n):
        b = rng.random() < 0.3
        area_b = 1.0 if rng.random() < (0.85 if b else 0.10) else 0.0
        log_income = rng.gauss(10.9 if not b else 10.75, 0.4)
        dti = min(0.9, max(0.02, rng.gauss(0.32, 0.12)))
        delinq = min(6, int(rng.expovariate(1.6)))
        hist = max(0.0, rng.gauss(9, 5))
        z = -2.6 + 5.0 * (dti - 0.32) + 0.55 * delinq - 0.06 * (hist - 9) - 0.9 * (log_income - 10.85)
        p_true = 1 / (1 + math.exp(-z))
        true_default = rng.random() < p_true
        recorded = true_default or (b and rng.random() < label_bias)   # past practice recorded extra defaults for group B
        rows.append({"b": b, "area_b": area_b, "log_income": log_income, "dti": dti, "delinq": delinq,
                     "history_years": hist, "true": true_default, "recorded": recorded})
    return rows

def standardise(rows, feats):
    st = {}
    for f in feats:
        v = [r[f] for r in rows]; m = sum(v) / len(v); sd = (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5 or 1.0
        st[f] = (m, sd)
    return st

def fit(rows, feats, label="recorded", epochs=300, lr=0.5):
    st = standardise(rows, feats); w = [0.0] * (len(feats) + 1)
    X = [[1.0] + [(r[f] - st[f][0]) / st[f][1] for f in feats] for r in rows]; y = [1.0 if r[label] else 0.0 for r in rows]
    n = len(rows)
    for _ in range(epochs):
        g = [0.0] * len(w)
        for x, t in zip(X, y):
            p = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, x))))
            for j in range(len(w)): g[j] += (p - t) * x[j]
        w = [wj - lr * gj / n for wj, gj in zip(w, g)]
    return {"feats": feats, "st": st, "w": w}

def contributions(m, r):
    return {f: m["w"][j + 1] * (r[f] - m["st"][f][0]) / m["st"][f][1] for j, f in enumerate(m["feats"])}

def risk(m, r):
    return m["w"][0] + sum(contributions(m, r).values())

def auc(scores, labels):
    pos = [s for s, l in zip(scores, labels) if l]; neg = [s for s, l in zip(scores, labels) if not l]
    allv = sorted([(s, 1) for s in pos] + [(s, 0) for s in neg]); rank = 0; rs = 0.0; i = 0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]: j += 1
        avg = (i + j + 1) / 2
        rs += avg * sum(1 for k in range(i, j) if allv[k][1]); i = j
    return (rs - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))

def evaluate(m, test, approve_share=0.70):
    sc = [risk(m, r) for r in test]; cut = sorted(sc)[int(approve_share * len(sc))]
    appr = [s < cut for s in sc]
    def rate(sel): v = [a for a, r in zip(appr, test) if sel(r)]; return sum(v) / len(v)
    def default_among_approved(): v = [r["true"] for a, r in zip(appr, test) if a]; return sum(v) / len(v)
    ra, rb = rate(lambda r: not r["b"]), rate(lambda r: r["b"])
    tpr_a = rate(lambda r: not r["b"] and not r["true"]); tpr_b = rate(lambda r: r["b"] and not r["true"])
    return {"auc_vs_recorded": round(auc(sc, [r["recorded"] for r in test]), 4), "auc_vs_true": round(auc(sc, [r["true"] for r in test]), 4),
            "approval_rate_a": round(ra, 4), "approval_rate_b": round(rb, 4), "adverse_impact_ratio": round(rb / ra, 3),
            "approval_rate_creditworthy_a": round(tpr_a, 4), "approval_rate_creditworthy_b": round(tpr_b, 4),
            "true_default_rate_among_approved": round(default_among_approved(), 4)}

def reason_codes(m, r, k=4):
    c = contributions(m, r)
    return [NAMES[f] for f, v in sorted(c.items(), key=lambda kv: -kv[1]) if v > 0][:k]

def check_letter(letter_reasons, codes, scored):
    """A letter passes only if it states exactly the principal reasons from the scoring system, in order, and nothing unscored."""
    if any(x not in [NAMES[f] for f in scored] for x in letter_reasons): return "mentions unscored or invented factor"
    if letter_reasons != codes: return "does not match principal reasons"
    return "ok"

def experiment(n=20_000):
    rows = applicants(n); train, test = rows[: n // 2], rows[n // 2:]
    m_all, m_fair = fit(train, FEATURES_ALL), fit(train, FEATURES_FAIR)
    res = {"with_area_code": evaluate(m_all, test), "without_area_code": evaluate(m_fair, test)}
    res["weights_with_area_code"] = {f: round(w, 3) for f, w in zip(["intercept"] + FEATURES_ALL, m_all["w"])}
    sc = sorted(((risk(m_fair, r), i) for i, r in enumerate(test)), reverse=True)
    denied = [test[i] for _, i in sc[: int(0.3 * len(test))]]
    codes = [reason_codes(m_fair, r) for r in denied]
    res["reason_code_counts"] = {}
    for cs in codes:
        for x in cs[:1]: res["reason_code_counts"][x] = res["reason_code_counts"].get(x, 0) + 1
    c0 = codes[0]
    mutants = {"exact": list(c0), "adds unscored factor": c0[:3] + ["marital status"], "drops principal reason": c0[1:],
               "vague internal policy": ["did not meet our internal standards"], "reordered": list(reversed(c0))}
    res["letter_checks"] = {k: check_letter(v, c0, FEATURES_FAIR) for k, v in mutants.items()}
    return res
