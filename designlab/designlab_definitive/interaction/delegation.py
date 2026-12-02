"""Progressive delegation and user-controlled autonomy.

Autonomy levels: 0 suggest, 1 draft for approval, 2 act with notification and undo window, 3 act silently.
Effective level = min(user's chosen ceiling, organization policy ceiling, evidence level). Evidence level
is earned per task type from the Wilson lower bound of the rate at which people approved proposals
without edits, and dropped one level on any incident.
"""
from itertools import product
from integration.migration import wilson

GATES = {1: 0.0, 2: 0.95, 3: 0.99}     # lower-bound thresholds to earn levels 2 and 3
MIN_N = {2: 200, 3: 1000}

def evidence_level(approved_unedited, n, incidents_30d):
    lvl = 1
    lo = wilson(approved_unedited, n)[0] if n else 0.0
    for L in (2, 3):
        if n >= MIN_N[L] and lo >= GATES[L]:
            lvl = L
    return max(0, lvl - (1 if incidents_30d else 0))

def effective(user_ceiling, org_ceiling, ev):
    return min(user_ceiling, org_ceiling, ev)

def exhaustive_check():
    """Property: effective level never exceeds any of its three inputs, for all combinations."""
    bad = 0; n = 0
    for u, o, e in product(range(4), repeat=3):
        n += 1; x = effective(u, o, e)
        bad += x > u or x > o or x > e
    return n, bad
