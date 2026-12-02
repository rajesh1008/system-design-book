"""STRIPS-style state-space search over the rebooking domain: greedy, uniform cost, A*, beam.

A state is a frozenset of ground facts. Actions have preconditions, add and delete lists and a cost,
exactly as in STRIPS. Executable constraints from domain.violations filter actions before they are
offered (the symbolic half of a neuro-symbolic planner).
"""
import heapq, itertools
from dataclasses import dataclass
from .domain import OPTIONS, COMP, DELAY_GBP_PER_HOUR, APPROVAL_ABOVE_GBP, violations

@dataclass(frozen=True)
class Action:
    name: str
    pre: frozenset
    add: frozenset
    dele: frozenset
    cost: float

def build_actions(constrained=True):
    acts = []
    for code, o in OPTIONS.items():
        if constrained and violations(o): continue
        acts.append(Action(f"choose({code})", frozenset({"case_loaded"}), frozenset({f"chosen:{code}"}),
                           frozenset({"case_loaded"}), o.fare_diff))      # fare difference is visible now
        acts.append(Action(f"hold({code})", frozenset({f"chosen:{code}"}), frozenset({f"held:{code}"}), frozenset(), 0))
        nxt = f"approved:{code}"
        if o.fare_diff > APPROVAL_ABOVE_GBP:
            acts.append(Action(f"request_approval({code})", frozenset({f"held:{code}"}), frozenset({nxt}), frozenset(), 0))
        else:
            acts.append(Action(f"skip_approval({code})", frozenset({f"held:{code}"}), frozenset({nxt}), frozenset(), 0))
        for comp, (c, extra_h, _) in COMP.items():
            if constrained and violations(o, comp): continue
            # ticketing commits the delay; its cost is revealed only now
            acts.append(Action(f"ticket({code},{comp})", frozenset({nxt}), frozenset({"ticketed"}), frozenset(),
                               c + (o.delay_h + extra_h) * DELAY_GBP_PER_HOUR))
    acts.append(Action("notify", frozenset({"ticketed"}), frozenset({"notified"}), frozenset(), 0))
    acts.append(Action("verify_effects", frozenset({"notified"}), frozenset({"verified"}), frozenset(), 0))
    return acts

START = frozenset({"case_loaded"})
GOAL = frozenset({"verified"})

def successors(state, acts):
    for a in acts:
        if a.pre <= state:
            t = (state - a.dele) | a.add
            if t != state:          # STRIPS no-ops are never useful and would let a myopic loop spin
                yield a, t

def h_zero(state): return 0.0

def make_h_delay(constrained=True):
    """Admissible: the cheapest remaining delay cost among options still reachable from this state."""
    def h(state):
        if "ticketed" in state: return 0.0
        chosen = [f.split(":")[1] for f in state if f.startswith("chosen:")]
        codes = chosen or [c for c, o in OPTIONS.items() if not (constrained and violations(o))]
        return min(OPTIONS[c].delay_h * DELAY_GBP_PER_HOUR for c in codes)
    return h

def best_first(acts, h, weight_g=1.0, weight_h=1.0, start=START, goal=GOAL):
    """Generic best-first search. (1,1)=A*, (1,0)=uniform cost, (0,1)=greedy best-first."""
    tie = itertools.count(); frontier = [(0.0, next(tie), 0.0, start, [])]; best_g = {start: 0.0}; expanded = 0
    while frontier:
        f, _, g, s, path = heapq.heappop(frontier)
        if g > best_g.get(s, float("inf")): continue
        if goal <= s: return path, g, expanded
        expanded += 1
        for a, t in successors(s, acts):
            g2 = g + a.cost
            if g2 < best_g.get(t, float("inf")):
                best_g[t] = g2
                heapq.heappush(frontier, (weight_g * g2 + weight_h * h(t), next(tie), g2, t, path + [a.name]))
    return None, float("inf"), expanded

def greedy_myopic(acts, start=START, goal=GOAL):
    """Commit to the cheapest immediate action at every step, never revisit (how a naive loop behaves)."""
    s, path, g = start, [], 0.0
    while not goal <= s:
        options = sorted(successors(s, acts), key=lambda at: (at[0].cost, at[0].name))
        if not options: return None, float("inf")
        a, s = options[0]; path.append(a.name); g += a.cost
    return path, g

def beam(acts, width, score=lambda g, s: g, start=START, goal=GOAL, max_depth=10):
    layer = [(0.0, start, [])]; done = []
    for _ in range(max_depth):
        cand = []
        for g, s, path in layer:
            if goal <= s: done.append((g, path)); continue
            for a, t in successors(s, acts): cand.append((g + a.cost, t, path + [a.name]))
        if not cand: break
        cand.sort(key=lambda x: (score(x[0], x[1]), x[2])); layer = cand[:width]
    done += [(g, p) for g, s, p in layer if goal <= s]
    if not done: return None, float("inf")
    g, p = min(done, key=lambda x: (x[0], x[1])); return p, g

def exact_cost_to_go(acts, state):
    path, g, _ = best_first(acts, h_zero, start=state)
    return g
