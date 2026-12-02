"""A Python mirror of tla/LakeshoreRefund.tla with a breadth-first explicit-state checker.

The semantics follow the TLA+ specification action by action, so that the number of
distinct reachable states can be compared with TLC's count. Safety only: liveness is
checked by TLC.
"""
from collections import deque, namedtuple

S = namedtuple("S", "msgs wstate approval payments keySeen ledger rejected badPay dup crashes parts partitioned")

class Config(namedtuple("Config", "workers max_dup max_crash max_partition idempotent check_at_exec reconcile_first")):
    pass

FIXED = Config(2, 1, 1, 1, True, True, True)

def init(cfg):
    return S(1, ("idle",) * cfg.workers, "pending", 0, False, False, False, False, 0, 0, 0, False)

def _w(s, i, v):
    t = list(s.wstate); t[i] = v; return tuple(t)

def successors(s, cfg):
    """Yields (action name, next state). Mirrors Next in the TLA+ module."""
    if s.dup < cfg.max_dup: yield "Duplicate", s._replace(msgs=s.msgs + 1, dup=s.dup + 1)
    if s.approval == "pending":
        yield "Grant", s._replace(approval="granted"); yield "Deny", s._replace(approval="denied")
    if s.approval in ("pending", "granted"): yield "Expire", s._replace(approval="expired")
    if not s.partitioned and s.parts < cfg.max_partition: yield "Partition", s._replace(partitioned=True, parts=s.parts + 1)
    if s.partitioned: yield "Heal", s._replace(partitioned=False)
    if quiescent(s): yield "Terminated", s
    for i in range(cfg.workers):
        st = s.wstate[i]
        if st == "idle" and s.msgs > 0 and s.approval != "pending" and not (cfg.reconcile_first and s.partitioned):
            t = s._replace(msgs=s.msgs - 1)
            if s.ledger or s.rejected: pass
            elif cfg.reconcile_first and s.keySeen: t = t._replace(wstate=_w(s, i, "called"))
            elif s.approval in ("denied", "expired"): t = t._replace(rejected=True)
            else: t = t._replace(wstate=_w(s, i, "claimed"))
            yield f"Claim({i})", t
        if st == "claimed" and not s.partitioned:
            for lost in (False, True):
                if cfg.idempotent and s.keySeen:
                    t = s._replace(wstate=_w(s, i, "claimed" if lost else "called"))
                elif cfg.check_at_exec and s.approval != "granted":
                    t = s._replace(rejected=True, wstate=_w(s, i, "idle"))
                else:
                    t = s._replace(payments=s.payments + 1, keySeen=True, badPay=s.badPay or s.approval != "granted",
                                   wstate=_w(s, i, "claimed" if lost else "called"))
                yield f"Call({i},{lost})", t
        if st == "called": yield f"Record({i})", s._replace(ledger=True, wstate=_w(s, i, "idle"))
        if st != "idle" and s.crashes < cfg.max_crash:
            yield f"Crash({i})", s._replace(wstate=_w(s, i, "idle"), msgs=s.msgs + 1, crashes=s.crashes + 1)

def quiescent(s): return s.msgs == 0 and all(w == "idle" for w in s.wstate) and s.approval != "pending"

INVARIANTS = {
    "AtMostOnePayment": lambda s: s.payments <= 1,
    "NoPaymentWithoutApproval": lambda s: not s.badPay,
    "LedgerMatchesProvider": lambda s: (not quiescent(s)) or ((s.payments == 1) == s.ledger),
    "NotBothPaidAndRejected": lambda s: not (s.ledger and s.rejected),
}

def check(cfg, max_states=2_000_000):
    """Breadth-first search. Returns (distinct states, None) or (count, (invariant, trace))."""
    s0 = init(cfg); parent = {s0: None}; q = deque([s0])
    while q:
        s = q.popleft()
        for name, inv in INVARIANTS.items():
            if not inv(s):
                trace = []; cur = s
                while cur is not None:
                    p = parent[cur]; trace.append((p[1] if p else "Init", cur)); cur = p[0] if p else None
                return len(parent), (name, list(reversed(trace)))
        for act, t in successors(s, cfg):
            if t not in parent:
                parent[t] = (s, act); q.append(t)
                if len(parent) > max_states: raise RuntimeError("state bound exceeded")
    return len(parent), None

def deadlocks(cfg):
    """States with no successor at all (TLC's deadlock check)."""
    s0 = init(cfg); seen = {s0}; q = deque([s0]); dead = []
    while q:
        s = q.popleft(); succ = list(successors(s, cfg))
        if not succ: dead.append(s)
        for _, t in succ:
            if t not in seen: seen.add(t); q.append(t)
    return dead
