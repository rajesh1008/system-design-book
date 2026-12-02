"""Rebooking as a constraint satisfaction and optimisation problem: backtracking with forward checking,
then branch and bound on cost."""
from .domain import OPTIONS, COMP, APPROVAL_ABOVE_GBP, violations, plan_cost

VARS = ("flight", "comp", "approval")

def domains():
    return {"flight": list(OPTIONS), "comp": list(COMP), "approval": [False, True]}

def consistent(a):
    if "flight" in a:
        o = OPTIONS[a["flight"]]
        if violations(o): return False
        if "comp" in a and violations(o, a["comp"]): return False
        if "approval" in a and violations(o, approved=a["approval"]): return False
        if "approval" in a and a["approval"] and o.fare_diff <= APPROVAL_ABOVE_GBP: return False  # no needless approvals
    return True

def cost(a):
    return plan_cost(OPTIONS[a["flight"]], a["comp"])

def solve(constraints_on=True):
    """Returns (best assignment, best cost, nodes visited, all feasible solutions)."""
    best = [None, float("inf")]; nodes = [0]; sols = []
    def ok(a): return consistent(a) if constraints_on else True
    def bt(a, doms):
        nodes[0] += 1
        if len(a) == len(VARS):
            c = cost(a); sols.append((dict(a), c))
            if c < best[1]: best[0], best[1] = dict(a), c
            return
        var = next(v for v in VARS if v not in a)
        for val in doms[var]:
            a[var] = val
            if ok(a):
                # forward check: every remaining variable must keep at least one consistent value
                if all(any(ok({**a, w: x}) for x in doms[w]) for w in VARS if w not in a):
                    if var != "flight" or plan_cost(OPTIONS[val], "none") < best[1] or not constraints_on:
                        bt(a, doms)
            del a[var]
    bt({}, domains())
    return best[0], best[1], nodes[0], sols
