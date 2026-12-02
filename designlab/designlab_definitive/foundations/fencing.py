"""Leases and fencing tokens: a paused worker must not commit after its lease is gone."""

class LeaseService:
    def __init__(self, ttl):
        self.ttl = ttl; self.holder = None; self.expires = -1; self.token = 0
    def acquire(self, who, now):
        if self.holder is not None and now < self.expires and self.holder != who:
            return None
        self.token += 1; self.holder = who; self.expires = now + self.ttl
        return self.token

class LedgerWithoutFencing:
    def __init__(self): self.writes = []
    def write(self, who, value, token=None): self.writes.append((who, value)); return True

class FencedLedger:
    """The resource, not the lock service, enforces order: it rejects any token older than the highest seen."""
    def __init__(self): self.writes = []; self.max_token = 0
    def write(self, who, value, token):
        if token < self.max_token:
            return False
        self.max_token = token; self.writes.append((who, value, token)); return True

def paused_worker_scenario(ledger):
    leases = LeaseService(ttl=10)
    t1 = leases.acquire("worker-1", now=0)        # worker-1 owns case C1
    # worker-1 pauses (GC, preemption, slow model call) from t=1 to t=15
    t2 = leases.acquire("worker-2", now=12)       # lease expired; worker-2 takes over
    ok2 = ledger.write("worker-2", "refund C1 issued once", t2)
    ok1 = ledger.write("worker-1", "refund C1 issued again", t1)  # wakes up, still believes it holds the lease
    return t1, t2, ok2, ok1, list(ledger.writes)
