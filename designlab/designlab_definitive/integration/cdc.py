"""Log-based change data capture versus polling an updated_at column.

A hypothetical booking table receives inserts, updates and deletes. The write-ahead log records
every change with a log sequence number (LSN). A log reader emits every change in order and resumes
from a committed LSN. A poller wakes every `interval` time units and selects rows whose updated_at
is newer than its watermark: it sees only the latest state of each row at poll time and never sees
a delete (the row is gone).
"""
import random

def workload(n_ops=20_000, n_keys=500, seed=11):
    rng = random.Random(seed); t = 0; live = set(); ops = []
    for lsn in range(1, n_ops + 1):
        t += rng.expovariate(1.0)
        k = rng.randrange(n_keys)
        if k not in live:
            op = "insert"; live.add(k)
        elif rng.random() < 0.1:
            op = "delete"; live.discard(k)
        else:
            op = "update"
        ops.append((lsn, t, op, k))
    return ops

def log_reader(ops, crash_at=None, committed_every=100):
    emitted, committed = [], 0
    i = 0
    while i < len(ops):
        lsn = ops[i][0]
        if crash_at is not None and lsn == crash_at:
            crash_at = None
            i = next(j for j, o in enumerate(ops) if o[0] > committed)   # resume after committed LSN
            continue
        emitted.append(ops[i])
        if lsn % committed_every == 0:
            committed = lsn
        i += 1
    return emitted

def poller(ops, interval=10.0):
    state, seen_changes, watermark, deletes_seen = {}, 0, -1.0, 0
    next_poll = interval; i = 0; n = len(ops)
    while i < n:
        while i < n and ops[i][1] <= next_poll:
            _, t, op, k = ops[i]
            if op == "delete": state.pop(k, None)
            else: state[k] = t
            i += 1
        changed = [k for k, t in state.items() if t > watermark]
        seen_changes += len(changed)
        watermark = next_poll; next_poll += interval
    return seen_changes, deletes_seen

def compare(interval=10.0, seed=11):
    ops = workload(seed=seed)
    em = log_reader(ops, crash_at=10_050)
    unique = {o[0] for o in em}
    polled, deletes = poller(ops, interval)
    n_del = sum(1 for o in ops if o[2] == "delete")
    return {"changes": len(ops), "deletes": n_del,
            "log_emitted": len(em), "log_unique": len(unique), "log_redelivered": len(em) - len(unique),
            "poll_observed": polled, "poll_missed_share": round(1 - polled / len(ops), 3), "poll_deletes_seen": deletes}
