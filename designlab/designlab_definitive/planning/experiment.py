"""Comparative experiment: every planner on the same hypothetical Lakeshore rebooking problem.
Run: python3 -m planning.experiment   (from companion/designlab_definitive)"""
import random, statistics, json, sys
from . import search, htn, csp, mdp, mcts, validate, budgets
from .domain import OPTIONS, P_APPROVAL, QUERY_COST, CACHE_TPR, CACHE_FPR, best_total
from foundations.dag import critical_path

def deterministic_table():
    rows = []
    acts = search.build_actions(); acts_u = search.build_actions(constrained=False)
    p, g = search.greedy_myopic(acts); rows.append(("greedy (myopic)", p[0], g, None))
    for name, wg, wh, h in (("uniform cost (h=0)", 1, 1, search.h_zero), ("A* (h=delay bound)", 1, 1, search.make_h_delay()),
                            ("greedy best-first (h only)", 0, 1, search.make_h_delay())):
        p, g, n = search.best_first(acts, h, wg, wh); rows.append((name, p[0], g, n))
    for w in (1, 2, 3):
        p, g = search.beam(acts, w); rows.append((f"beam width {w} (score=g)", p[0], g, None))
    steps, trace = htn.plan(); rows.append(("HTN (policy-ordered methods)", "choose(%s)" % steps[0][1], best_total(steps[0][1]), None))
    a, c, nodes, _ = csp.solve(); rows.append(("CSP + branch and bound", "choose(%s)" % a["flight"], c, nodes))
    p, g, n = search.best_first(acts_u, search.make_h_delay(False)); rows.append(("A* without executable constraints", p[0], g, n))
    return rows

def simulate(policy, n, seed):
    """Execute a policy in the stochastic world with replanning; returns mean and 95% CI of cost."""
    rng = random.Random(seed); T1, T3, T4 = best_total("F1"), best_total("F3"), best_total("F4"); costs = []
    for _ in range(n):
        avail = rng.random() < OPTIONS["F1"].p_available
        approve = rng.random() < P_APPROVAL
        says = rng.random() < (CACHE_TPR if avail else CACHE_FPR)
        if policy == "greedy": c = T3
        elif policy == "astar_replan":      # optimistic plan: try F1; on failure replan, only F3 remains
            c = T1 if avail else T3
        elif policy == "mdp": c = T4 if approve else T3
        elif policy == "pomdp_query":
            c = QUERY_COST + ((T1 if avail else T3) if says else (T4 if approve else T3))
        costs.append(c)
    m = statistics.fmean(costs); s = statistics.pstdev(costs)
    return m, 1.96 * s / n ** 0.5

def main(n=1_000_000, seeds=(2026, 7, 99)):
    out = {}
    out["deterministic"] = deterministic_table()
    V, pol, sweeps = mdp.value_iteration(mdp.build_mdp(OPTIONS["F1"].p_available))
    out["mdp"] = {"V_start": V["start"], "policy": pol["start"], "sweeps": sweeps,
                  "Q": mdp.q_values(mdp.build_mdp(OPTIONS["F1"].p_available), V), "breakeven_p1": mdp.breakeven_p1()}
    out["evpi"] = mdp.evpi(OPTIONS["F1"].p_available)
    out["evsi"] = mdp.evsi(OPTIONS["F1"].p_available)
    out["pomdp_root"] = mdp.pomdp_root(OPTIONS["F1"].p_available)
    best, q, counts, sub = mcts.uct(OPTIONS["F1"].p_available)
    out["mcts"] = {"best": best, "Q": q, "visits": counts, "after_query": sub}
    out["simulation"] = {seed: {p: tuple(round(x, 3) for x in simulate(p, n, seed)) for p in ("greedy", "astar_replan", "mdp", "pomdp_query")} for seed in seeds}
    steps, trace = htn.plan(); deps = htn.to_dag(steps)
    out["htn"] = {"steps": [s[0] for s in steps], "trace": trace, "critical_path": critical_path(deps, htn.durations(deps))}
    steps2, trace2 = htn.plan({"available": {"F1": False}})
    out["htn_F1_gone"] = {"steps": [s[0] + ":" + s[1] for s in steps2], "trace": trace2}
    bad = {"flight": "F4", "comp": "meal", "steps": {"search": [], "hold": ["search"], "ticket": ["hold"],
           "approval": ["ticket"], "notify": ["ticket"], "verify_effects": ["notify"]}}
    cyc = {"flight": "F2", "comp": "meal", "steps": {"hold": ["ticket"], "ticket": ["hold"]}}
    out["validation"] = {"bad_order": validate.validate(bad), "cycle_and_mct": validate.validate(cyc),
                         "repair_after_F1_gone": validate.repair(("F1",))[:2]}
    out["budgets"] = {"0.98^20": budgets.chain_success(0.98, 20), "0.99^50": budgets.chain_success(0.99, 50),
                      "0.95^10": budgets.chain_success(0.95, 10), "n_for_0.9_at_0.99": budgets.steps_for_target(0.99, 0.9),
                      "checks_0.98_20_r0.8_s0.9": budgets.chain_success_with_checks(0.98, 20, 0.8, 0.9),
                      "majority_q0.7": {k: budgets.majority_accuracy(0.7, k) for k in (1, 3, 5, 9)},
                      "choose_k_q0.7_V10_c0.2": budgets.choose_k(0.7, 10, 0.2),
                      "act_threshold_L400_C6": budgets.act_threshold(400, 6)}
    return out

if __name__ == "__main__":
    r = main()
    for row in r["deterministic"]: print("%-36s %-12s cost=%6.1f nodes=%s" % row)
    for k in r:
        if k != "deterministic": print(k, "=", r[k])
