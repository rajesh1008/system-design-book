"""Event sourcing and CQRS for a refund aggregate.

Commands are validated against the aggregate rebuilt from its events, appended with optimistic
concurrency (expected version). A projection (read model) is updated asynchronously with lag.
Snapshots shorten replay; an upcaster converts v1 events (amount in dollars, float) to v2 (cents, int).
"""
import random

class ConcurrencyError(Exception):
    pass

class Store:
    def __init__(self):
        self.streams = {}
    def read(self, sid, from_version=0):
        return self.streams.get(sid, [])[from_version:]
    def version(self, sid):
        return len(self.streams.get(sid, []))
    def append(self, sid, events, expected):
        if self.version(sid) != expected:
            raise ConcurrencyError(f"{sid}: expected {expected}, at {self.version(sid)}")
        self.streams.setdefault(sid, []).extend(events)

def upcast(ev):
    if ev.get("v", 1) == 1 and ev["type"] in ("Paid", "Refunded"):
        return {"type": ev["type"], "v": 2, "cents": round(ev["amount"] * 100)}
    return ev

def apply(state, ev):
    ev = upcast(ev)
    s = dict(state)
    if ev["type"] == "Paid": s["paid"] = s.get("paid", 0) + ev["cents"]
    elif ev["type"] == "Refunded": s["refunded"] = s.get("refunded", 0) + ev["cents"]
    return s

def rebuild(events, snapshot=None):
    state = dict(snapshot["state"]) if snapshot else {}
    for ev in events:
        state = apply(state, ev)
    return state

def refund(store, sid, cents, expected=None, snapshot=None):
    """Command handler: invariant refunded + cents <= paid, checked on the write side."""
    v = store.version(sid) if expected is None else expected
    base = snapshot["version"] if snapshot else 0
    st = rebuild(store.read(sid, base)[: v - base], snapshot)
    if st.get("refunded", 0) + cents > st.get("paid", 0):
        return "rejected: exceeds paid"
    store.append(sid, [{"type": "Refunded", "v": 2, "cents": cents}], v)
    return "accepted"

def race(n_bookings=2_000, seed=13, lag_events=3, check="write_side", agents=2):
    """Two agents each try to refund the remaining balance of the same booking at about the same time.
    check='read_model': each validates against a projection lagging by `lag_events` and appends without
    an expected version. check='write_side': each validates in the command handler with expected version,
    retrying once after a conflict."""
    rng = random.Random(seed); over = conflicts = 0
    for b in range(n_bookings):
        store = Store(); sid = f"B{b}"
        paid = rng.randrange(10_000, 90_000)
        prior = [{"type": "Paid", "v": 2, "cents": paid}] + [
            {"type": "Refunded", "v": 2, "cents": rng.randrange(500, 3_000)} for _ in range(rng.randrange(0, 4))]
        store.append(sid, prior, 0)
        if check == "read_model":
            lagged = rebuild(store.read(sid)[: max(1, len(prior) - lag_events)])
            remaining = lagged.get("paid", 0) - lagged.get("refunded", 0)
            for _agent in range(agents):
                store.streams[sid].append({"type": "Refunded", "v": 2, "cents": remaining})
        else:
            v = store.version(sid); st = rebuild(store.read(sid)); remaining = st["paid"] - st.get("refunded", 0)
            results = []
            for _agent in range(agents):
                try:
                    results.append(refund(store, sid, remaining, expected=v))
                except ConcurrencyError:
                    conflicts += 1
                    results.append(refund(store, sid, remaining))     # retry: re-read, re-validate
        st = rebuild(store.read(sid))
        over += st.get("refunded", 0) > st["paid"]
    return {"bookings": n_bookings, "check": check, "agents": agents, "over_refunded": over, "conflicts": conflicts}

def snapshot_check(n_events=10_000, every=500, seed=17):
    rng = random.Random(seed); store = Store(); sid = "S"
    evs = [{"type": "Paid", "v": 1, "amount": 1_000_000.0}]
    for i in range(n_events - 1):
        evs.append({"type": "Refunded", "v": 1 if i < n_events // 2 else 2,
                    **({"amount": round(rng.uniform(0.01, 5), 2)} if i < n_events // 2 else {"cents": rng.randrange(1, 500)})})
    store.append(sid, evs, 0)
    full = rebuild(store.read(sid))
    snaps = {}
    for k in range(every, n_events, every):
        snaps[k] = {"version": k, "state": rebuild(store.read(sid)[:k])}
    last = max(snaps)
    via_snap = rebuild(store.read(sid, last), snaps[last])
    return {"events": n_events, "equal": full == via_snap, "replayed_full": n_events, "replayed_with_snapshot": n_events - last,
            "refunded_cents": full["refunded"]}
