"""A stateful simulator (a small "digital twin" of a booking system) with synthetic user personas.

Component accuracy versus system success: a scripted agent whose model step picks the right flight with
probability p_pick, calling tools that fail transiently with probability p_tool, under a harness that retries
idempotent calls up to r times. Personas change how often a user changes their mind mid-flow (which the agent
must handle by re-searching; a harness that leaves the old choice in context books the wrong one) and how often they answer a confirmation ambiguously (which the agent must clarify).
Two agents booking from one inventory also exercise contention (a minimal multi-agent simulation).
"""
import random

PERSONAS = {"decisive": {"mind_change": 0.02, "ambiguous": 0.02, "share": 0.5},
            "hesitant": {"mind_change": 0.25, "ambiguous": 0.10, "share": 0.3},
            "terse":    {"mind_change": 0.05, "ambiguous": 0.30, "share": 0.2}}

class Airline:
    def __init__(self, seats=40): self.seats = seats; self.held = {}; self.ticketed = set()
    def hold(self, who, rng, p_tool):
        if rng.random() < p_tool: raise TimeoutError
        if who in self.held: return True                      # idempotent per requester
        if self.seats <= 0: return False
        self.seats -= 1; self.held[who] = True; return True
    def ticket(self, who, rng, p_tool):
        if rng.random() < p_tool: raise TimeoutError
        if who not in self.held: return False
        self.ticketed.add(who); return True

def call(fn, retries, *a):
    for i in range(retries + 1):
        try: return fn(*a)
        except TimeoutError:
            if i == retries: return None

def episode(rng, air, who, persona, p_pick=0.95, p_tool=0.05, retries=2, clarify=True, p_stale=0.3):
    P = PERSONAS[persona]
    picked_right = rng.random() < p_pick
    if rng.random() < P["mind_change"]:
        # the user changes their mind: the harness must replace the old choice in context; with probability
        # p_stale it does not (a stale-context bug), and the agent books the original choice
        if rng.random() < p_stale: return "stale choice after mind change"
        picked_right = rng.random() < p_pick                   # re-search: another model step
    if rng.random() < P["ambiguous"] and not clarify:
        return "acted on ambiguous confirmation"
    if not picked_right: return "wrong flight"
    h = call(air.hold, retries, who, rng, p_tool)
    if h is None: return "tool failure"
    if h is False: return "sold out"
    t = call(air.ticket, retries, who, rng, p_tool)
    if t is None: return "tool failure"
    return "ok"

def run(n=10_000, seed=103, **kw):
    rng = random.Random(seed); res = {}; by = {p: [0, 0] for p in PERSONAS}
    names = list(PERSONAS); weights = [PERSONAS[p]["share"] for p in names]
    for i in range(n):
        air = Airline(); persona = rng.choices(names, weights)[0]
        r = episode(rng, air, f"u{i}", persona, **kw); res[r] = res.get(r, 0) + 1
        by[persona][0] += r == "ok"; by[persona][1] += 1
    return {"success": round(res.get("ok", 0) / n, 4), "outcomes": dict(sorted(res.items())),
            "by_persona": {p: round(a / max(1, b), 4) for p, (a, b) in by.items()}}

def contention(n_users=60, seats=40, seed=107):
    """Two agents book for 60 users against 40 seats; holds are per requester, so no seat is sold twice."""
    rng = random.Random(seed); air = Airline(seats); ok = sold_out = 0
    for i in range(n_users):
        r = call(air.hold, 2, f"u{i}", rng, 0.05)
        if r: ok += 1 if call(air.ticket, 2, f"u{i}", rng, 0.05) else 0
        elif r is False: sold_out += 1
    return {"ticketed": len(air.ticketed), "seats": seats, "oversold": max(0, len(air.ticketed) - seats), "sold_out_refusals": sold_out}
