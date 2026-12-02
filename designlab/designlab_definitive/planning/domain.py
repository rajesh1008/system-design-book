"""The hypothetical Lakeshore rebooking problem used by every planner in Chapter 11.

All figures are HYPOTHETICAL teaching values, not Lakeshore data and not airline data.
Cost is in GBP-equivalent: fare difference + compensation + delay_hours * DELAY_GBP_PER_HOUR.
"""
from dataclasses import dataclass

DELAY_GBP_PER_HOUR = 20      # hypothetical value placed on each hour of passenger delay
MIN_CONNECTION_MIN = 45      # hypothetical Lakeshore policy: minimum connection time
APPROVAL_ABOVE_GBP = 200     # fare differences above this need a human approval
GOODWILL_CAP_GBP = 500       # per-case cap on fare difference plus compensation
MAX_DELAY_H = 24

@dataclass(frozen=True)
class Option:
    code: str
    label: str
    delay_h: float
    fare_diff: int
    connection_min: int | None   # None for a direct flight
    p_available: float           # probability the seat can actually be held (stochastic model)

OPTIONS = {
    "F1": Option("F1", "same carrier, direct", 3, 180, None, 0.45),
    "F2": Option("F2", "same carrier, via hub", 5, 40, 35, 1.0),
    "F3": Option("F3", "next morning, same carrier", 16, 0, None, 1.0),
    "F4": Option("F4", "partner airline, direct", 4, 260, None, 1.0),
}
P_APPROVAL = 0.9            # probability a reviewer approves a fare difference above the threshold
QUERY_COST = 1              # GBP-equivalent cost of one seat-inventory read
# The inventory cache (Chapter 5: a stale copy) is an imperfect sensor for F1's real availability.
CACHE_TPR = 0.9             # P(cache says available | seat really available)
CACHE_FPR = 0.3             # P(cache says available | seat really gone)

# Compensation packages: (code, cost, extra_delay_h, satisfies)
COMP = {
    "none": (0, 0, "none"),
    "meal": (15, 0, "meal"),
    "lounge": (30, 0, "meal"),
    "hotel_airport": (145, 0, "overnight"),     # hotel 120 + meal 25
    "hotel_partner": (120, 1, "overnight"),     # hotel 95 + meal 25, one extra hour of transfer
}

def required_comp(opt):
    if opt.delay_h >= 12: return "overnight"
    if opt.delay_h >= 2: return "meal"
    return "none"

def comp_ok(opt, comp):
    need = required_comp(opt); got = COMP[comp][2]
    return need == got

def violations(opt, comp=None, approved=None):
    """Executable constraints. Returns the list of rule names the choice breaks."""
    v = []
    if opt.connection_min is not None and opt.connection_min < MIN_CONNECTION_MIN: v.append("min_connection_time")
    if opt.delay_h > MAX_DELAY_H: v.append("max_delay")
    if comp is not None:
        if not comp_ok(opt, comp): v.append("compensation_rule")
        if opt.fare_diff + COMP[comp][0] > GOODWILL_CAP_GBP: v.append("goodwill_cap")
    if approved is not None and opt.fare_diff > APPROVAL_ABOVE_GBP and not approved: v.append("approval_required")
    return v

def plan_cost(opt, comp):
    c, extra_h, _ = COMP[comp]
    return opt.fare_diff + c + (opt.delay_h + extra_h) * DELAY_GBP_PER_HOUR

def best_total(code, constrained=True):
    opt = OPTIONS[code]
    if constrained and violations(opt): return None
    vals = [plan_cost(opt, c) for c in COMP if not (constrained and violations(opt, c))]
    return min(vals) if vals else None
