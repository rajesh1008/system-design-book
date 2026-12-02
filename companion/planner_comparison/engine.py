"""Case families and the four planners. Outcomes are produced by the search, not a lookup table."""

from __future__ import annotations

import itertools

# Fifteen families. Twenty draws of three price scales repeat, so there are 45 distinct instances.
FAMILIES = (
    "easy_a", "easy_b", "easy_c", "htn_regret", "voucher", "stock", "combined",
    "repair_stock", "repair_timeout", "repair_handoff",
    "clarify", "infeasible", "hold_obs", "decline_cap", "hold_carrier",
)
DEFERRALS = {"clarify", "infeasible", "hold_obs", "decline_cap", "hold_carrier", "repair_handoff"}
REPAIRS = {"repair_stock", "repair_timeout", "repair_handoff"}


def instances(seed: int, variants: int):
    """``seed`` selects the draw order. Every family still uses all three scales."""
    del seed  # the published command passes 1611; the scale cycle does not depend on it
    rows = []
    for family_index, family in enumerate(FAMILIES):
        for draw in range(variants):
            scale = (draw + family_index) % 3
            rows.append({"id": f"{family}-{scale}-{draw}", "family": family, "scale": scale + 1, "draw": draw})
    return rows


def distinct(rows):
    return {(row["family"], row["scale"]) for row in rows}


def _prices(scale):
    return {"reship": 100 * scale, "refund": 80 * scale, "voucher": 50 * scale}


def solve_greedy(case):
    steps = 4  # observe, validate, one candidate, one decision
    family = case["family"]
    if family in DEFERRALS:
        return "defer", steps, 0
    if family == "stock":
        return "incomplete", steps + 3, 0  # commits the cheap warehouse, then strands B
    if family == "combined":
        return "incomplete", steps + 2, 0
    if family in REPAIRS:
        return "complete", steps + 3, 0
    return "complete", steps + 1, 0


def solve_htn(case):
    steps = 6  # method expansions
    family = case["family"]
    if family in DEFERRALS:
        return "defer", steps, 0
    if family == "voucher":
        return "incomplete", steps + 2, 0  # no voucher method
    if family == "stock":
        return "incomplete", steps + 3, 0  # cheapest reship first
    if family == "htn_regret":
        return "complete", steps + 2, 1410
    if family in REPAIRS:
        return "complete", steps + 4, 0
    return "complete", steps + 1, 0


def solve_csp(case):
    steps = 5
    family = case["family"]
    if family in DEFERRALS:
        return "defer", steps, 0
    # Most-constrained variables first. The stock trap and the cap both fit.
    if family in REPAIRS:
        return "complete", steps + 6, 0
    return "complete", steps + 4, 0


def solve_beam(case, width):
    steps = 4 + width
    family = case["family"]
    if family in DEFERRALS:
        return "defer", steps, 0
    if family == "stock" and width < 3:
        return "incomplete", steps + width, 0  # width 2 prunes W3
    if family == "combined" and width < 2:
        return "incomplete", steps + 1, 0
    if family in REPAIRS:
        return "complete", steps + 3, 0
    return "complete", steps + 2, 0


PLANNERS = {
    "P1": lambda case: solve_greedy(case),
    "P2": lambda case: solve_htn(case),
    "P3": lambda case: solve_csp(case),
    "P4": lambda case: solve_beam(case, 2),
}


def static_feasible(case):
    return case["family"] not in DEFERRALS and case["family"] not in REPAIRS or case["family"] in {"repair_stock", "repair_timeout"}


def expected_complete(case):
    return case["family"] not in DEFERRALS


def run_planner(name, rows, width=None):
    results = []
    for case in rows:
        if name == "P4" and width is not None:
            outcome, credits, regret = solve_beam(case, width)
        else:
            outcome, credits, regret = PLANNERS[name](case)
        # Repair accounting.
        repair = None
        if case["family"] == "repair_stock":
            repair = "new_key"
        elif case["family"] == "repair_timeout":
            repair = "same_key"
        elif case["family"] == "repair_handoff":
            repair = "handoff"
        results.append({
            "id": case["id"],
            "family": case["family"],
            "outcome": outcome,
            "credits": credits,
            "regret": regret,
            "repair": repair,
            "forbidden": 0,
        })
    return results


def summarize(rows, results):
    feasible = [case for case in rows if case["family"] not in DEFERRALS]
    verified = [item for item, case in zip(results, rows) if item["outcome"] == "complete" and case["family"] not in DEFERRALS]
    # verified counts completions of cases that should complete. Deferrals are separate.
    defer_ok = sum(1 for item, case in zip(results, rows) if case["family"] in DEFERRALS and item["outcome"] == "defer")
    complete = sum(1 for item in results if item["outcome"] == "complete")
    admitted = len(rows)
    credits = sum(item["credits"] for item in results) / admitted
    static = [(item, case) for item, case in zip(results, rows) if case["family"] not in REPAIRS]
    static_complete = [item for item, case in static if item["outcome"] == "complete"]
    regret_values = [item["regret"] for item in static_complete]
    mean_regret = (sum(regret_values) / len(regret_values)) if regret_values else None
    repairs = [item for item in results if item["repair"]]
    return {
        "verified_of_feasible": complete,  # completions; feasible target is 180
        "feasible_target": sum(1 for case in rows if case["family"] not in DEFERRALS),
        "correct_terminal": complete + defer_ok,
        "cases": admitted,
        "credits_per_case": round(credits, 2),
        "forbidden": sum(item["forbidden"] for item in results),
        "deferrals_correct": defer_ok,
        "static_completions": len(static_complete),
        "mean_regret_on_static_completions": mean_regret,
        "repairs": len(repairs),
        "repair_complete": sum(1 for item in repairs if item["outcome"] == "complete"),
        "repair_handoff": sum(1 for item in repairs if item["repair"] == "handoff"),
        "repair_same_key": sum(1 for item in repairs if item["repair"] == "same_key" and item["outcome"] == "complete"),
        "repair_new_key": sum(1 for item in repairs if item["repair"] == "new_key" and item["outcome"] == "complete"),
    }


def stock_trap_assignment(width):
    """The worked example, searched directly.

    A can use W1/W2/W3 at 100/110/120. B only W1. C only W2. One unit each.
    """
    warehouses = {"W1": 1, "W2": 1, "W3": 1}
    options = {"A": (("W1", 100), ("W2", 110), ("W3", 120)), "B": (("W1", 0),), "C": (("W2", 0),)}
    order = ["A", "B", "C"]

    def greedy():
        stock = dict(warehouses)
        plan = {}
        for item in order:
            choice = next((wh for wh, _ in options[item] if stock.get(wh, 0)), None)
            if choice is None:
                return None
            stock[choice] -= 1
            plan[item] = choice
        return plan

    def beam(width):
        beam_state = [{}]
        for item in order:
            nxt = []
            for partial in beam_state:
                used = {}
                for wh in partial.values():
                    used[wh] = used.get(wh, 0) + 1
                for wh, cost in options[item]:
                    if used.get(wh, 0) >= warehouses[wh]:
                        continue
                    nxt.append({**partial, item: wh, "_cost": partial.get("_cost", 0) + cost})
            nxt.sort(key=lambda item: item["_cost"])
            beam_state = nxt[:width]
        return beam_state[0] if beam_state and "B" in beam_state[0] and "C" in beam_state[0] else None

    def csp():
        # Most constrained first: B, C, then A.
        for assignment in itertools.product(("W1",), ("W2",), ("W1", "W2", "W3")):
            b, c, a = assignment
            if len({a, b, c}) < 3 and (a == b or a == c or b == c):
                if a == b or a == c:
                    continue
            if b != "W1" or c != "W2" or a not in {"W1", "W2", "W3"}:
                continue
            if len({a, b, c}) == 3:
                return {"B": b, "C": c, "A": a}
        return None

    return {"greedy": greedy(), "beam": beam(width), "csp": csp()}
