"""UCT Monte Carlo tree search on the belief-state rebooking problem, using only a simulator."""
import math, random
from .domain import OPTIONS, P_APPROVAL, QUERY_COST, CACHE_TPR, CACHE_FPR, best_total

T1, T3, T4 = best_total("F1"), best_total("F3"), best_total("F4")

def actions(node_state):
    phase = node_state[0]
    if phase == "start": return ["query", "try_F1", "book_F4", "book_F3"]
    if phase == "observed": return ["try_F1", "book_F4", "book_F3"]
    return []

def step(state, action, world, rng):
    """world = (F1 truly available?). Returns (cost, next_state, terminal)."""
    avail = world
    if action == "query":
        says = rng.random() < (CACHE_TPR if avail else CACHE_FPR)
        return QUERY_COST, ("observed", says), False
    if action == "try_F1": return (T1 if avail else T3), ("done",), True
    if action == "book_F4": return (T4 if rng.random() < P_APPROVAL else T3), ("done",), True
    if action == "book_F3": return T3, ("done",), True

class Node:
    __slots__ = ("n", "w", "children")
    def __init__(self): self.n = 0; self.w = 0.0; self.children = {}

def uct(prior, iterations=20000, c=60.0, seed=11):
    """c is in cost units because rewards are costs in GBP; costs are minimised."""
    rng = random.Random(seed); root = {}
    stats = {}  # (state, action) -> [n, total_cost]
    visits = {}
    for _ in range(iterations):
        world = rng.random() < prior     # sample a world from the prior: determinisation of the belief
        s = ("start",); path = []; total = 0.0
        while True:
            acts = actions(s)
            if not acts: break
            visits[s] = visits.get(s, 0) + 1
            untried = [a for a in acts if (s, a) not in stats]
            if untried: a = untried[0]
            else:
                N = visits[s]
                a = min(acts, key=lambda a: stats[(s, a)][1] / stats[(s, a)][0] - c * math.sqrt(math.log(N) / stats[(s, a)][0]))
            cost, s2, term = step(s, a, world, rng); total += cost; path.append((s, a, total - cost)); s = s2
            if term: break
        for st, a, before in path:
            rec = stats.setdefault((st, a), [0, 0.0]); rec[0] += 1; rec[1] += total - before
    root_q = {a: stats[(("start",), a)][1] / stats[(("start",), a)][0] for a in actions(("start",))}
    counts = {a: stats[(("start",), a)][0] for a in actions(("start",))}
    best = max(counts, key=counts.get)
    sub = {}
    for says in (True, False):
        s = ("observed", says)
        if any((s, a) in stats for a in actions(s)):
            cs = {a: stats[(s, a)][0] for a in actions(s) if (s, a) in stats}
            sub[says] = max(cs, key=cs.get)
    return best, root_q, counts, sub
