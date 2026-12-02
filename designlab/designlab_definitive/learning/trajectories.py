"""Synthetic agent trajectories for a flight-change agent.

Each trajectory is a list of tool calls; a failing one ends in an error message. Failures are planted from
known root causes so that clustering can be scored against ground truth.
"""
import random

TOOLS = ["get_booking", "search_flights", "check_fare_rules", "hold_seat", "price_change", "request_approval",
         "ticket", "notify", "lookup_customer", "refund_quote"]
# The planted reusable procedure (a "skill"): the steps that every successful change performs in order
CHANGE_SKILL = ("get_booking", "search_flights", "check_fare_rules", "hold_seat", "price_change")
ROOT_CAUSES = {
    "fare_rules_timeout": ("check_fare_rules", ["timeout after {t} ms calling fare-rules service", "fare-rules upstream timed out ({t} ms)"]),
    "seat_gone": ("hold_seat", ["hold failed: seat {s} no longer available", "seat {s} unavailable at hold"]),
    "currency_mismatch": ("price_change", ["price mismatch: quote in {c} but booking in USD", "currency {c} does not match booking currency USD"]),
    "approval_expired": ("ticket", ["approval token expired before ticketing", "ticketing refused: approval expired"]),
}

def generate(n=1_200, seed=61, fail_rate=0.25):
    rng = random.Random(seed); out = []
    for i in range(n):
        steps = list(CHANGE_SKILL)
        if rng.random() < 0.3: steps.insert(1, "lookup_customer")
        steps += ["request_approval", "ticket", "notify"]
        if rng.random() < fail_rate:
            cause = rng.choice(sorted(ROOT_CAUSES)); tool, msgs = ROOT_CAUSES[cause]
            msg = rng.choice(msgs).format(t=rng.choice([3000, 5000, 8000]), s=f"{rng.randint(1, 40)}{rng.choice('ABCDEF')}", c=rng.choice(["EUR", "GBP", "CAD"]))
            steps = steps[:steps.index(tool) + 1]
            out.append({"id": i, "steps": steps, "ok": False, "error": msg, "cause": cause})
        else:
            if rng.random() < 0.15:   # noise: some successful runs do extra lookups
                steps.insert(rng.randint(1, len(steps) - 1), rng.choice(["refund_quote", "lookup_customer"]))
            out.append({"id": i, "steps": steps, "ok": True, "error": None, "cause": None})
    return out
