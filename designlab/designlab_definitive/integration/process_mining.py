"""Process discovery on a synthetic, hypothetical refund-handling event log.

Generates cases from a known process with variants, then discovers the directly-follows graph,
variant frequencies and rework, scores activities as automation candidates, and measures
fitness of traces against a reference model (a deterministic automaton).
"""
import random
from collections import Counter, defaultdict

def generate(n_cases=2_000, seed=3):
    rng = random.Random(seed); log = []
    for c in range(n_cases):
        t = ["receive", "classify"]
        kind = rng.choices(["involuntary", "voluntary", "dispute"], [0.55, 0.35, 0.10])[0]
        if kind == "involuntary":
            t += ["check_eligibility", "compute_amount", "issue_refund"]
        elif kind == "voluntary":
            t += ["check_eligibility", "check_fare_rules", "compute_amount"]
            if rng.random() < 0.15:
                t += ["request_documents", "check_eligibility", "compute_amount"]   # rework loop
            t += ["approve", "issue_refund"]
        else:
            t += ["request_documents", "manual_review"]
            if rng.random() < 0.5:
                t += ["approve", "issue_refund"]
            else:
                t += ["deny"]
        if rng.random() < 0.03:
            t.insert(2, "escalate")          # off-model deviation
        t.append("close")
        dur = {a: rng.lognormvariate(1.0 if a != "manual_review" else 3.0, 0.5) for a in sorted(set(t))}
        log.append([(a, dur[a]) for a in t])
    return log

def dfg(log):
    g = Counter()
    for tr in log:
        acts = [a for a, _ in tr]
        g.update(zip(acts, acts[1:]))
    return g

def variants(log):
    return Counter(tuple(a for a, _ in tr) for tr in log)

def rework_share(log):
    return sum(1 for tr in log if len({a for a, _ in tr}) < len(tr)) / len(log)

REFERENCE = {  # state -> {activity: next_state}
    "s0": {"receive": "s1"}, "s1": {"classify": "s2"},
    "s2": {"check_eligibility": "e", "request_documents": "d"},
    "e": {"compute_amount": "c", "check_fare_rules": "f"}, "f": {"compute_amount": "c"},
    "c": {"issue_refund": "i", "approve": "a", "request_documents": "r"},
    "r": {"check_eligibility": "e2"}, "e2": {"compute_amount": "c2"}, "c2": {"approve": "a"},
    "a": {"issue_refund": "i"}, "d": {"manual_review": "m"}, "m": {"approve": "a", "deny": "x"},
    "i": {"close": "end"}, "x": {"close": "end"},
}

def fits(trace):
    s = "s0"
    for a in trace:
        s = REFERENCE.get(s, {}).get(a)
        if s is None:
            return False
    return s == "end"

def fitness(log):
    return sum(fits([a for a, _ in tr]) for tr in log) / len(log)

BOOKENDS = {"receive", "close"}   # case boundaries, not work

def automation_candidates(log):
    """Score = cases touching the activity × median handling time × determinism, where determinism is
    the share of the activity's occurrences followed by its most common successor."""
    occ, time, succ = Counter(), defaultdict(list), defaultdict(Counter)
    for tr in log:
        for i, (a, d) in enumerate(tr):
            occ[a] += 1; time[a].append(d)
            if i + 1 < len(tr): succ[a][tr[i + 1][0]] += 1
    rows = []
    for a in occ:
        if a in BOOKENDS:
            continue
        ts = sorted(time[a]); med = ts[len(ts) // 2]
        det = (max(succ[a].values()) / sum(succ[a].values())) if succ[a] else 1.0
        rows.append((a, occ[a], round(med, 2), round(det, 3), round(occ[a] * med * det, 1)))
    return sorted(rows, key=lambda r: -r[4])
