"""Dual write versus transactional outbox with an idempotent inbox, under injected crashes.

Each operation commits a refund row to the service database and must publish exactly one
RefundIssued event that a downstream consumer (the finance ledger) applies exactly once.
Crashes are injected independently at each step with probability p. A crashed operation is retried
by the caller (with the same idempotency key) until it completes, as a durable workflow would.
"""
import random

def run(strategy, n=10_000, p=0.02, reject_p=0.01, seed=7):
    """Return (events on the broker, committed keys). reject_p: the database rejects the commit
    (constraint or validation failure) and the operation is abandoned, as a business rule would."""
    rng = random.Random(seed)
    db, outbox, published = set(), [], []
    for k in range(n):
        crash = rng.random() < p
        rejected = rng.random() < reject_p
        if strategy == "dual_write_commit_first":
            if rejected:
                continue
            db.add(k)
            if crash:          # crash before publish; the retry finds the row and reports success
                continue
            published.append(k)
        elif strategy == "dual_write_publish_first":
            published.append(k)
            if rejected:       # event is already out; the row never exists
                continue
            if crash:          # crash before commit; the retry publishes again and commits
                published.append(k)
            db.add(k)
        elif strategy == "outbox":
            if rejected:       # row and outbox record roll back together
                continue
            db.add(k); outbox.append(k)
        else:
            raise ValueError(strategy)
    if strategy == "outbox":
        for k in outbox:
            published.append(k)
            while rng.random() < p:      # relay crashed after publish, before marking sent
                published.append(k)
    return published, db

def consume(published, dedupe):
    applied, seen = {}, set()
    for k in published:
        # consumer may also crash after applying but before acking: redelivery
        if dedupe:
            if k in seen:
                continue
            seen.add(k)
        applied[k] = applied.get(k, 0) + 1
    return applied

def score(strategy, n=10_000, p=0.02, reject_p=0.01, seed=7, dedupe=True, consumer_crash_p=0.0):
    published, db = run(strategy, n, p, reject_p, seed)
    rng = random.Random(seed + 1)
    delivered = []
    for k in published:
        delivered.append(k)
        if rng.random() < consumer_crash_p:
            delivered.append(k)   # redelivered because ack was lost
    applied = consume(delivered, dedupe)
    keys = set(range(n))
    return {
        "strategy": strategy, "dedupe": dedupe,
        "lost": sum(1 for k in keys if k in db and k not in applied),
        "phantom": sum(1 for k in applied if k not in db),
        "applied_twice_or_more": sum(1 for k, c in applied.items() if c > 1),
        "broker_duplicates": len(published) - len(set(published)),
    }
