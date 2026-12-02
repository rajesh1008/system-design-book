"""Validate a proposed plan (for example, JSON produced by a model) before anything executes,
and repair it by replanning from the current state."""
from foundations.dag import topo_order, CycleError
from .domain import OPTIONS, COMP, APPROVAL_ABOVE_GBP, violations
from . import search

REQUIRED_ORDER = [("hold", "ticket"), ("ticket", "notify"), ("notify", "verify_effects")]

def validate(proposal):
    """proposal: {"flight": code, "comp": comp, "steps": {step: [deps]}}. Returns a list of findings."""
    f = []
    code, comp, steps = proposal.get("flight"), proposal.get("comp"), proposal.get("steps", {})
    if code not in OPTIONS: return [f"unknown flight {code!r}"]
    o = OPTIONS[code]
    f += [f"constraint: {v}" for v in violations(o, comp if comp in COMP else None)]
    if comp not in COMP: f.append(f"unknown compensation {comp!r}")
    try:
        order = topo_order({k: set(v) for k, v in steps.items()})
    except CycleError as e:
        return f + [f"cycle among {e.args[0]}"]
    pos = {s: i for i, s in enumerate(order)}
    if o.fare_diff > APPROVAL_ABOVE_GBP:
        if "approval" not in steps: f.append("missing step: approval (fare difference above threshold)")
        elif "approval" not in _ancestors(steps, "ticket"): f.append("ordering: ticket does not depend on approval")
    for a, b in REQUIRED_ORDER:
        if a not in steps or b not in steps: f.append(f"missing step: {a if a not in steps else b}")
        elif a not in _ancestors(steps, b): f.append(f"ordering: {b} does not depend on {a}")
    return f

def _ancestors(steps, node, seen=None):
    seen = set() if seen is None else seen
    for p in steps.get(node, []):
        if p not in seen: seen.add(p); _ancestors(steps, p, seen)
    return seen

def repair(observed_unavailable=()):
    """Replan from the current state with A*, excluding options observed to be unavailable."""
    acts = [a for a in search.build_actions() if not any(f"({c}" in a.name for c in observed_unavailable)]
    return search.best_first(acts, search.make_h_delay())
