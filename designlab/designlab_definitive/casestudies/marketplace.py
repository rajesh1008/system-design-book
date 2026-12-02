"""Case study 12: federated marketplace for agents."""
import itertools, random
from collections import deque

# --- Escrow state machine, explored exhaustively ------------------------------------------------------------
# States: created, funded, in_progress, delivered, disputed, released, refunded, split, cancelled
# Money: buyer, escrow, provider balances; price P. Invariants: money conserved; terminal states hold no escrow;
# released and refunded are mutually exclusive; every non-terminal state has a timeout path to a terminal one.
P = 100
TERMINAL = {"released", "refunded", "split", "cancelled"}

def step(s, ev):
    st, buyer, esc, prov = s
    if st == "created" and ev == "fund" and buyer >= P: return ("funded", buyer - P, esc + P, prov)
    if st == "created" and ev in ("cancel", "timeout"): return ("cancelled", buyer, esc, prov)
    if st == "funded" and ev == "start": return ("in_progress", buyer, esc, prov)
    if st == "funded" and ev in ("cancel", "timeout"): return ("refunded", buyer + esc, 0, prov)
    if st == "in_progress" and ev == "deliver": return ("delivered", buyer, esc, prov)
    if st == "in_progress" and ev == "timeout": return ("refunded", buyer + esc, 0, prov)
    if st == "delivered" and ev in ("accept", "timeout"): return ("released", buyer, 0, prov + esc)   # silence = acceptance after the review window
    if st == "delivered" and ev == "dispute": return ("disputed", buyer, esc, prov)
    if st == "disputed" and ev == "rule_provider": return ("released", buyer, 0, prov + esc)
    if st == "disputed" and ev == "rule_buyer": return ("refunded", buyer + esc, 0, prov)
    if st == "disputed" and ev in ("rule_split", "timeout"): return ("split", buyer + esc // 2, 0, prov + esc - esc // 2)
    return None

EVENTS = ["fund", "cancel", "timeout", "start", "deliver", "accept", "dispute", "rule_provider", "rule_buyer", "rule_split"]

def explore(initial=("created", 150, 0, 0)):
    seen = {initial}; q = deque([initial]); violations = []; edges = 0
    total = sum(initial[1:])
    while q:
        s = q.popleft()
        if sum(s[1:]) != total: violations.append(("money not conserved", s))
        if s[0] in TERMINAL and s[2] != 0: violations.append(("escrow left in terminal state", s))
        nxt = [step(s, e) for e in EVENTS]; nxt = [n for n in nxt if n]
        if s[0] not in TERMINAL and not nxt: violations.append(("stuck", s))
        if s[0] not in TERMINAL and step(s, "timeout") is None and s[0] != "created": violations.append(("no timeout path", s))
        if s[0] in TERMINAL and nxt: violations.append(("terminal state has exits", s))
        for n in nxt:
            edges += 1
            if n not in seen: seen.add(n); q.append(n)
    return {"states": len(seen), "transitions": edges, "violations": violations,
            "terminal_states": sorted({s[0] for s in seen if s[0] in TERMINAL})}

def paths_to_terminal(initial=("created", 150, 0, 0), max_len=8):
    """Count all event sequences reaching a terminal state; check none reaches two terminal outcomes."""
    count = 0; outcomes = {}
    def walk(s, path):
        nonlocal count
        if s[0] in TERMINAL:
            count += 1; outcomes[s[0]] = outcomes.get(s[0], 0) + 1; return
        if len(path) >= max_len: return
        for e in EVENTS:
            n = step(s, e)
            if n: walk(n, path + [e])
    walk(initial, [])
    return {"complete_paths": count, "by_outcome": dict(sorted(outcomes.items()))}

# --- Reputation under a Sybil attack -----------------------------------------------------------------------
def reputation_study(seed=163, n_honest=40):
    """Providers have true quality q. Honest buyers rate 5 with probability q (else 1). An attacker creates 60
    fresh accounts that each leave one 5-star rating for a low-quality provider. Compare: naive mean rating;
    ratings counted only from verified, settled transactions; and a Bayesian average with a prior of 20
    pseudo-ratings at the market mean."""
    rng = random.Random(seed)
    providers = {f"p{i}": rng.uniform(0.6, 0.95) for i in range(n_honest)}; providers["bad"] = 0.35
    ratings = {p: [] for p in providers}
    for p, q in providers.items():
        for _ in range(rng.randint(5, 60)):
            ratings[p].append((5 if rng.random() < q else 1, True))
    for _ in range(60): ratings["bad"].append((5, False))                      # Sybil ratings, no settled transaction
    mean_all = sum(r for rs in ratings.values() for r, v in rs if v) / sum(1 for rs in ratings.values() for r, v in rs if v)
    def naive(p): rs = [r for r, _ in ratings[p]]; return sum(rs) / len(rs)
    def verified(p): rs = [r for r, v in ratings[p] if v]; return sum(rs) / len(rs)
    def bayes(p): rs = [r for r, v in ratings[p] if v]; return (sum(rs) + 20 * mean_all) / (len(rs) + 20)
    rank = lambda f: sorted(providers, key=lambda p: -f(p)).index("bad") + 1
    return {"providers": len(providers), "bad_true_quality_rank": sorted(providers, key=lambda p: -providers[p]).index("bad") + 1,
            "bad_rank_naive": rank(naive), "bad_rank_verified_only": rank(verified), "bad_rank_verified_bayes": rank(bayes),
            "bad_scores": {"naive": round(naive("bad"), 2), "verified": round(verified("bad"), 2), "bayes": round(bayes("bad"), 2)}}

# --- Estimates ---------------------------------------------------------------------------------------------
ASSUME = {"buyer_orgs": 2_000, "tasks_per_org_day": 150, "peak_factor": 4, "discovery_queries_per_task": 3,
          "mean_price_usd": 0.80, "fee_rate": 0.08, "dispute_rate": 0.006, "minutes_per_dispute": 12}

def estimates(a=ASSUME):
    tasks = a["buyer_orgs"] * a["tasks_per_org_day"]; avg_tps = tasks / 86_400; peak = avg_tps * a["peak_factor"]
    disputes = tasks * a["dispute_rate"]
    return {"tasks_per_day": tasks, "avg_tasks_per_s": round(avg_tps, 2), "peak_tasks_per_s": round(peak, 1),
            "peak_discovery_qps": round(peak * a["discovery_queries_per_task"], 1), "gmv_usd_per_day": round(tasks * a["mean_price_usd"]),
            "fee_revenue_usd_per_day": round(tasks * a["mean_price_usd"] * a["fee_rate"]), "disputes_per_day": round(disputes),
            "dispute_staff_hours_per_day": round(disputes * a["minutes_per_dispute"] / 60, 1)}
