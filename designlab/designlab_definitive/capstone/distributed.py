"""Step 7: distributed task execution with leases, idempotency keys and fencing tokens.

A discrete-event simulation of W workers pulling refund tasks from a queue. Each task takes a lease; a
worker that crashes or pauses loses it when it expires, and the task is handed to another worker. Fault
rates and durations are STATED ASSUMPTIONS. Each attempt can:
  crash before the effect (task retried after lease expiry),
  crash after the effect but before the acknowledgement (effect applied; task retried),
  pause past its lease (a 'zombie' that wakes and writes after the task was reassigned).
The effect ledger is run three ways: no protection, idempotency keys only, and idempotency keys plus
fencing tokens (a write carries the lease token; the ledger rejects tokens older than the newest issued).
"""
import heapq, math, random

FAULTS = {"crash_before": 0.02, "crash_after": 0.02, "pause": 0.01}
LEASE_S, RESTART_S, PAUSE_S = 30.0, 20.0, 75.0

def durations(n, rng):
    return [math.exp(rng.gauss(math.log(6.0), 0.6)) for _ in range(n)]   # median 6 s, heavy right tail

def simulate(n_tasks=2000, workers=16, seed=707, mode="fenced"):
    rng = random.Random(seed); dur = durations(n_tasks, rng)
    queue = list(range(n_tasks)); ready_at = {}                 # task -> time it becomes available again
    issued = {}                                                 # task -> newest lease token
    done = set(); applied = {}; stale_accepted = stale_rejected = dup_suppressed = 0
    effects_applied = 0; events = []; tie = 0; token = 0
    free = [(0.0, w) for w in range(workers)]; heapq.heapify(free)
    def write(task, tok, t):
        nonlocal effects_applied, stale_accepted, stale_rejected, dup_suppressed
        stale = tok < issued[task]
        if mode == "fenced" and stale: stale_rejected += 1; return False
        if stale: stale_accepted += 1
        if mode in ("idempotent", "fenced") and task in applied: dup_suppressed += 1; return True
        applied[task] = applied.get(task, 0) + 1; effects_applied += 1; return True
    t_end = 0.0; pending = []
    while queue or pending or events:
        # next free worker
        t, w = heapq.heappop(free)
        # release any tasks whose lease expired by t
        pending.sort()
        while pending and pending[0][0] <= t: queue.insert(0, pending.pop(0)[1])   # retries go to the head of the queue
        # deliver zombie writes that are due
        while events and events[0][0] <= t:
            te, _, task, tok = heapq.heappop(events); write(task, tok, te)
        if not queue:
            nxt = min([p[0] for p in pending] + [e[0] for e in events] + [float("inf")])
            if nxt == float("inf"): break
            heapq.heappush(free, (max(t, nxt), w)); continue
        task = queue.pop(0)
        if task in done: heapq.heappush(free, (t, w)); continue
        token += 1; issued[task] = token; tok = token
        d = dur[task]; r = rng.random()
        if r < FAULTS["crash_before"]:
            pending.append((t + LEASE_S, task)); heapq.heappush(free, (t + RESTART_S, w))
        elif r < FAULTS["crash_before"] + FAULTS["crash_after"]:
            write(task, tok, t + d); pending.append((t + LEASE_S, task)); heapq.heappush(free, (t + d + RESTART_S, w))
        elif r < sum(FAULTS.values()):
            tie += 1; heapq.heappush(events, (t + PAUSE_S + d, tie, task, tok))   # wakes after its lease expired
            pending.append((t + LEASE_S, task)); heapq.heappush(free, (t + PAUSE_S + d, w))
        else:
            if write(task, tok, t + d): done.add(task)
            else: pending.append((t + d, task))
            heapq.heappush(free, (t + d, w)); t_end = max(t_end, t + d)
    return {"mode": mode, "tasks": n_tasks, "completed": len(done), "effects_applied": effects_applied,
            "duplicate_effects": effects_applied - len(applied), "tasks_with_duplicates": sum(v > 1 for v in applied.values()),
            "duplicates_suppressed": dup_suppressed, "stale_writes_accepted": stale_accepted,
            "stale_writes_rejected": stale_rejected, "makespan_s": round(t_end, 1)}

def scaling(n_tasks=2000, seed=707, ws=(4, 8, 16, 32)):
    return {w: simulate(n_tasks, w, seed)["makespan_s"] for w in ws}

def hedging(n=20000, seed=708, hedge_q=0.95):
    """Tail latency with a backup attempt launched at the hedge_q quantile (safe only because effects are idempotent)."""
    rng = random.Random(seed); a = durations(n, rng); b = durations(n, rng)
    cut = sorted(a)[int(hedge_q * n)]
    hedged = [x if x <= cut else min(x, cut + y) for x, y in zip(a, b)]
    q = lambda xs, p: sorted(xs)[int(p * len(xs))]
    extra = sum(min(x, cut + y) - cut for x, y in zip(a, b) if x > cut) / sum(a)
    return {"p50_s": round(q(a, .5), 2), "p99_s": round(q(a, .99), 2), "p999_s": round(q(a, .999), 2),
            "hedged_p99_s": round(q(hedged, .99), 2), "hedged_p999_s": round(q(hedged, .999), 2),
            "extra_work_share": round(extra, 4)}
