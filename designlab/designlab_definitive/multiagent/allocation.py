"""Task allocation: round-robin, contract-net bidding, and the brute-force optimum on a small instance;
plus conflict detection when independently made plans reserve the same resource."""
import itertools, random

AGENTS = {"fares": {"caps": {"fare", "quote"}, "speed": 1.0}, "ops": {"caps": {"ticket", "seat", "quote"}, "speed": 1.5},
          "general": {"caps": {"fare", "ticket", "seat", "quote", "notify"}, "speed": 0.6}}

def tasks(seed=89, n=8):
    rng = random.Random(seed); kinds = ["fare", "ticket", "seat", "quote", "notify"]
    return [(f"t{i}", rng.choice(kinds), rng.choice([1, 2, 3, 4])) for i in range(n)]

def evaluate(assign, T):
    load = {a: 0.0 for a in AGENTS}; failures = 0
    for (tid, kind, size), a in zip(T, assign):
        if kind not in AGENTS[a]["caps"]: failures += 1; continue
        load[a] += size / AGENTS[a]["speed"]
    return {"makespan": round(max(load.values()), 2), "capability_failures": failures}

def round_robin(T):
    names = sorted(AGENTS); return [names[i % len(names)] for i in range(len(T))]

def contract_net(T):
    """Manager announces each task (largest first); capable agents bid their completion time; lowest bid wins."""
    load = {a: 0.0 for a in AGENTS}; out = [None] * len(T)
    for i in sorted(range(len(T)), key=lambda i: -T[i][2]):
        _, kind, size = T[i]
        bids = {a: load[a] + size / AGENTS[a]["speed"] for a in AGENTS if kind in AGENTS[a]["caps"]}
        win = min(sorted(bids), key=lambda a: bids[a]); out[i] = win; load[win] = bids[win]
    return out

def optimum(T):
    best = None
    for assign in itertools.product(sorted(AGENTS), repeat=len(T)):
        r = evaluate(assign, T)
        if r["capability_failures"] == 0 and (best is None or r["makespan"] < best["makespan"]): best = r
    return best

def compare(seeds=range(20)):
    rows = []
    for s in seeds:
        T = tasks(seed=89 + s); rows.append((evaluate(round_robin(T), T), evaluate(contract_net(T), T), optimum(T)))
    n = len(rows)
    return {"instances": n,
            "round_robin_capability_failures": sum(r[0]["capability_failures"] for r in rows),
            "contract_net_capability_failures": sum(r[1]["capability_failures"] for r in rows),
            "contract_net_mean_ratio_to_optimal": round(sum(r[1]["makespan"] / r[2]["makespan"] for r in rows) / n, 3),
            "contract_net_worst_ratio": round(max(r[1]["makespan"] / r[2]["makespan"] for r in rows), 3),
            "contract_net_optimal_instances": sum(abs(r[1]["makespan"] - r[2]["makespan"]) < 1e-9 for r in rows)}

def plan_conflicts(plans):
    """plans: {agent: [(resource, start, end)]}. Returns overlapping reservations across agents."""
    items = [(a, r, s, e) for a, p in plans.items() for r, s, e in p]; out = []
    for x, y in itertools.combinations(items, 2):
        if x[0] != y[0] and x[1] == y[1] and x[2] < y[3] and y[2] < x[3]: out.append((x, y))
    return out
