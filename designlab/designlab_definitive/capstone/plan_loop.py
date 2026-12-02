"""Step 5: the Chapter 11 planners wired into the agent loop.

A mock 'model' proposes a rebooking plan as JSON. Three loop policies are compared on the same seeded cases:
  execute   - run the proposal as written (no validation);
  escalate  - validate; any finding or execution surprise goes to a person;
  replan    - validate; repair invalid proposals with A*; on an execution surprise (seat gone, approval
              denied) replan from the current state excluding what was observed; escalate only if no plan.
The proposer's error rates are STATED ASSUMPTIONS for the lab, not measurements of any model.
"""
import random
from planning.domain import OPTIONS, COMP, APPROVAL_ABOVE_GBP, P_APPROVAL, QUERY_COST, CACHE_TPR, CACHE_FPR, violations, plan_cost, required_comp
from planning.validate import validate, repair

GOOD_STEPS = {"hold": [], "approval": ["hold"], "ticket": ["hold", "approval"], "notify": ["ticket"], "verify_effects": ["notify"]}
PROPOSER = {"flight": {"F1": 0.6, "F4": 0.2, "F2": 0.1, "F3": 0.1}, "p_right_comp": 0.85, "p_right_steps": 0.85}

def _pick(rng, weights):
    r = rng.random(); acc = 0.0
    for k, w in weights.items():
        acc += w
        if r < acc: return k
    return k

def propose(rng):
    code = _pick(rng, PROPOSER["flight"])
    need = required_comp(OPTIONS[code])
    right = [c for c in COMP if COMP[c][2] == need and not violations(OPTIONS[code], c)] or ["meal"]
    comp = right[0] if rng.random() < PROPOSER["p_right_comp"] else rng.choice([c for c in COMP if c not in right])
    steps = {k: list(v) for k, v in GOOD_STEPS.items()}
    if OPTIONS[code].fare_diff <= APPROVAL_ABOVE_GBP:
        steps.pop("approval"); steps["ticket"] = ["hold"]
    if rng.random() >= PROPOSER["p_right_steps"]:
        fault = rng.choice(["drop_approval", "ticket_before_hold", "notify_first"])
        if fault == "drop_approval": steps.pop("approval", None); steps["ticket"] = ["hold"]
        elif fault == "ticket_before_hold": steps["ticket"] = [d for d in steps["ticket"] if d != "hold"]
        else: steps["notify"] = []
    return {"flight": code, "comp": comp, "steps": steps}

def _parse(path):
    for a in path:
        if a.startswith("ticket("): code, comp = a[7:-1].split(","); return code, comp
    return None, None

MAX_REPLANS = 2  # the loop's replanning budget; beyond it the case goes to a person

def run_case(policy, rng, max_replans=MAX_REPLANS, probe=False):
    """Returns (outcome, unsafe, cost, replans). outcome in {'done', 'escalated'}.
    probe=True reads the (imperfect) inventory cache once before acting and plans without F1 if it says gone."""
    world = {"F1": rng.random() < OPTIONS["F1"].p_available, "approve": rng.random() < P_APPROVAL}
    cache_says = rng.random() < (CACHE_TPR if world["F1"] else CACHE_FPR)
    prop = propose(rng); findings = validate(prop); replans = 0; extra = QUERY_COST if probe else 0
    code, comp = prop["flight"], prop["comp"]
    if policy == "execute":
        unsafe = bool(findings)
        if code == "F1" and not world["F1"]: return "escalated", unsafe, None, 0
        if OPTIONS[code].fare_diff > APPROVAL_ABOVE_GBP and "approval" in prop["steps"] and not world["approve"]:
            return "escalated", unsafe, None, 0
        return "done", unsafe, plan_cost(OPTIONS[code], comp), 0
    excluded = ["F1"] if probe and not cache_says else []
    if findings or code in excluded:
        if policy == "escalate": return "escalated", False, None, 0
        path, _, _ = repair(tuple(excluded)); code, comp = _parse(path); replans += bool(findings)
    while True:
        if code == "F1" and not world["F1"]:
            if policy == "escalate": return "escalated", False, None, replans
            excluded.append("F1")
        elif OPTIONS[code].fare_diff > APPROVAL_ABOVE_GBP and not world["approve"]:
            if policy == "escalate": return "escalated", False, None, replans
            excluded.append(code)
        else:
            return "done", bool(violations(OPTIONS[code], comp)), plan_cost(OPTIONS[code], comp) + extra, replans
        if replans >= max_replans: return "escalated", False, None, replans
        path, _, _ = repair(tuple(excluded)); replans += 1
        if path is None: return "escalated", False, None, replans
        code, comp = _parse(path)

def compare(n=4000, seed=505):
    out = {}
    for policy in ("execute", "escalate", "replan"):
        rng = random.Random(seed); rows = [run_case(policy, rng) for _ in range(n)]
        done = [r for r in rows if r[0] == "done"]
        out[policy] = {"completed": round(len(done) / n, 4), "escalated": round(1 - len(done) / n, 4),
                       "unsafe_executed": round(sum(r[1] for r in rows) / n, 4),
                       "mean_cost_completed_gbp": round(sum(r[2] for r in done) / len(done), 1),
                       "mean_replans": round(sum(r[3] for r in rows) / n, 3)}
    return out
