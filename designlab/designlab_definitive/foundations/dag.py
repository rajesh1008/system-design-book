"""Plan steps as a DAG: Kahn ordering, cycle detection and critical path."""
from collections import deque

class CycleError(ValueError):
    pass

def topo_order(deps):
    """deps: step -> set of prerequisite steps. Returns a deterministic order or raises CycleError."""
    nodes = set(deps) | {p for ps in deps.values() for p in ps}
    indeg = {n: 0 for n in nodes}; out = {n: [] for n in nodes}
    for n, ps in deps.items():
        for p in ps:
            indeg[n] += 1; out[p].append(n)
    q = deque(sorted(n for n in nodes if indeg[n] == 0)); order = []
    while q:
        n = q.popleft(); order.append(n)
        for m in sorted(out[n]):
            indeg[m] -= 1
            if indeg[m] == 0: q.append(m)
    if len(order) != len(nodes):
        raise CycleError(sorted(n for n in nodes if indeg[n] > 0))
    return order

def critical_path(deps, dur):
    order = topo_order(deps); finish = {}; prev = {}
    for n in order:
        ps = deps.get(n, set())
        start = max((finish[p] for p in ps), default=0)
        prev[n] = max(ps, key=lambda p: finish[p]) if ps else None
        finish[n] = start + dur[n]
    end = max(finish, key=finish.get); path = []
    while end is not None: path.append(end); end = prev[end]
    return list(reversed(path)), max(finish.values())

REBOOK = {  # hypothetical Lakeshore rebooking plan; durations in seconds (illustrative)
    "load_case": set(), "check_policy": {"load_case"}, "search_flights": {"load_case"},
    "hold_seat": {"search_flights", "check_policy"}, "approval": {"hold_seat"},
    "ticket": {"approval"}, "refund_difference": {"ticket"}, "notify": {"ticket"},
    "verify_effects": {"refund_difference", "notify"},
}
REBOOK_DUR = {"load_case": 1, "check_policy": 2, "search_flights": 6, "hold_seat": 2, "approval": 300,
              "ticket": 4, "refund_difference": 3, "notify": 1, "verify_effects": 5}
