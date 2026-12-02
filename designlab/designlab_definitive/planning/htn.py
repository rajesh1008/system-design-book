"""A small total-order HTN planner (SHOP-style) for the rebooking task.

Compound tasks decompose by methods tried in the order the policy manual prefers them. The output
is a task network that is converted to a dependency graph and checked by foundations.dag.
"""
from .domain import OPTIONS, COMP, APPROVAL_ABOVE_GBP, violations, plan_cost

def methods_rebook(world):
    # order encodes Lakeshore's (hypothetical) policy preference, not cost
    for family, codes in (("same_carrier", ["F1", "F2"]), ("partner", ["F4"]), ("next_day", ["F3"])):
        for code in codes:
            yield family, code

def decompose(task, world, trace):
    if task == "rebook_passenger":
        for family, code in methods_rebook(world):
            o = OPTIONS[code]
            if violations(o): trace.append(f"method {family}/{code} rejected: {violations(o)}"); continue
            if not world.get("available", {}).get(code, True): trace.append(f"method {family}/{code} rejected: unavailable"); continue
            sub = decompose(("secure_seat", code), world, trace)
            if sub is None: continue
            trace.append(f"method {family}/{code} accepted")
            return sub + decompose(("settle", code), world, trace) + [("notify", code), ("verify_effects", code)]
        return None
    kind, code = task
    if kind == "secure_seat":
        steps = [("search", code), ("check_policy", code), ("hold", code)]
        if OPTIONS[code].fare_diff > APPROVAL_ABOVE_GBP:
            if world.get("approval_denied"): trace.append(f"approval for {code} denied"); return None
            steps.append(("approval", code))
        return steps + [("ticket", code)]
    if kind == "settle":
        o = OPTIONS[code]
        comp = min((c for c in COMP if not violations(o, c)), key=lambda c: plan_cost(o, c))
        steps = [("compensate:" + comp, code)]
        if o.fare_diff: steps.append(("charge_difference", code))
        return steps
    raise ValueError(task)

def plan(world=None):
    world = world or {}; trace = []
    steps = decompose("rebook_passenger", world, trace)
    return steps, trace

def to_dag(steps):
    """Dependencies: search and check_policy are independent; everything else follows its predecessors."""
    names = [s[0] for s in steps]; deps = {}
    for i, n in enumerate(names):
        if n == "search": deps[n] = set()
        elif n == "check_policy": deps[n] = set()
        elif n == "hold": deps[n] = {"search", "check_policy"}
        elif n in ("notify",) or n.startswith("compensate") or n == "charge_difference": deps[n] = {"ticket"}
        elif n == "verify_effects": deps[n] = {m for m in names if m == "notify" or m.startswith("compensate") or m == "charge_difference"}
        else: deps[n] = {names[i - 1]}
    return deps

DUR = {"search": 6, "check_policy": 2, "hold": 2, "approval": 300, "ticket": 4, "notify": 1,
       "charge_difference": 3, "verify_effects": 5}   # hypothetical seconds; approval is a human wait
def durations(deps):
    return {n: DUR.get(n, 2) for n in deps}
