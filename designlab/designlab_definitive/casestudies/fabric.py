"""Case study 1: an enterprise-wide governed agent fabric. Capacity estimates, propagation of a vulnerable
capability version with and without a registry, and composition-graph checks (cycles, depth, fan-out amplification).
Synthetic; seeded; standard library only. Every input is an assumption."""
import random

def estimates(teams=40, agents=200, tasks_per_agent_day=2500, calls_per_task=4, policy_ms=3.0, gw_rps_per_node=800):
    tasks = agents * tasks_per_agent_day; calls = tasks * calls_per_task; peak_rps = calls / 86400 * 3   # peak = 3x mean (assumed)
    return {"tasks_per_day": tasks, "tool_and_model_calls_per_day": calls, "peak_calls_per_s": round(peak_rps),
            "gateway_nodes_at_60pct": -(-int(peak_rps) // int(gw_rps_per_node * 0.6)) + 1,   # +1 for N+1
            "policy_decisions_per_s_peak": round(peak_rps), "policy_cpu_cores_at_peak": round(peak_rps * policy_ms / 1000, 1)}

def vulnerable_version(seed=101, teams=40, agents=200, caps=60, uses_per_agent=6, p_vendored=0.35, scan_find=0.8):
    """A flaw is found in one version of a popular capability. With the fabric, every agent resolves capabilities
    through the registry, so dependents are known and the gateway can block the bad version at once; patched
    versions roll out in 1-3 days. Without it, a share of agents vendored a copy (assumed 35%), found only by a
    code scan that finds 80% of copies; each found copy is patched by its team in 3-20 days; unfound ones stay."""
    rng = random.Random(seed); w = [1 / (c + 1) for c in range(caps)]; pop = rng.choices(range(caps), weights=w, k=agents * uses_per_agent)   # Zipf-like popularity
    use = {}; k = 0
    for a in range(agents):
        for _ in range(uses_per_agent): use.setdefault(a, set()).add(pop[k]); k += 1
    target = max(range(caps), key=lambda c: sum(c in s for s in use.values()))
    deps = [a for a in range(agents) if target in use[a]]
    fab_days = [0 for _ in deps]   # gateway blocks the vulnerable version immediately; exposure ends day 0
    fab_patch = [rng.randint(1, 3) for _ in deps]
    nofab_exposed = []; missed = 0
    for a in deps:
        vendored = rng.random() < p_vendored
        if not vendored: nofab_exposed.append(rng.randint(1, 3)); continue
        if rng.random() < scan_find: nofab_exposed.append(rng.randint(3, 20))
        else: missed += 1
    s = sorted(nofab_exposed)
    return {"dependents": len(deps), "fabric": {"exposure_days_max": max(fab_days), "patched_by_day": max(fab_patch), "unknown_dependents": 0,
                                              "agent_days_degraded_while_blocked": sum(fab_patch)},
            "no_fabric": {"found": len(nofab_exposed), "missed_copies": missed, "exposure_days_mean_found": round(sum(s) / len(s), 1),
                          "exposure_days_p90_found": s[int(0.9 * len(s))]}}

def composition(seed=102, caps=60, edges=80):
    """Capabilities may call other capabilities. The registry checks the call graph on registration: cycles are
    refused, and worst-case fan-out (product of fan-outs along the longest path) is reported against a limit."""
    rng = random.Random(seed); g = {c: set() for c in range(caps)}
    for _ in range(edges):
        a, b = rng.randrange(caps), rng.randrange(caps)
        if a != b: g[a].add(b)
    # find and count cycles by DFS colouring (back edges)
    WHITE, GREY, BLACK = 0, 1, 2; col = {c: WHITE for c in g}; back = []
    def dfs(u):
        col[u] = GREY
        for v in sorted(g[u]):
            if col[v] == GREY: back.append((u, v))
            elif col[v] == WHITE: dfs(v)
        col[u] = BLACK
    for c in sorted(g):
        if col[c] == WHITE: dfs(c)
    for u, v in back: g[u].discard(v)          # refuse the registrations that close a cycle
    memo = {}
    def depth(u):
        if u not in memo: memo[u] = 1 + max((depth(v) for v in g[u]), default=0)
        return memo[u]
    calls = {}
    def total_calls(u):   # calls triggered by one call to u, counting all descendants with multiplicity
        if u not in calls: calls[u] = 1 + sum(total_calls(v) for v in g[u])
        return calls[u]
    worst = max(g, key=total_calls)
    return {"registrations_refused_for_cycles": len(back), "max_depth": max(depth(c) for c in g),
            "worst_capability_calls_per_invocation": total_calls(worst), "capabilities_over_limit_50_calls": sum(total_calls(c) > 50 for c in g)}

def experiment():
    return {"estimates": estimates(), "vulnerable_version": vulnerable_version(), "composition": composition()}
