"""An executable implementation of the refund workflow, with contracts and an event log.

It is written as an ordinary program (objects, keys, amounts), not as a transition
relation, so that model-based testing can compare it with model.py step by step.
"""
from functools import wraps

class ContractViolation(AssertionError): pass

def contract(pre=None, post=None):
    """Design by contract: check a precondition on the arguments and a postcondition on the result."""
    def deco(fn):
        @wraps(fn)
        def inner(self, *a, **k):
            if pre and not pre(self, *a, **k): raise ContractViolation(f"pre {fn.__name__}{a}")
            r = fn(self, *a, **k)
            if post and not post(self, r, *a, **k): raise ContractViolation(f"post {fn.__name__}{a} -> {r}")
            return r
        return inner
    return deco

CAP_GBP = 500

class Provider:
    def __init__(self, idempotent): self.idempotent = idempotent; self.payments = []; self.keys = {}
    def pay(self, key, amount):
        if self.idempotent and key in self.keys: return self.keys[key]
        rid = f"r{len(self.payments) + 1}"; self.payments.append((key, amount)); self.keys[key] = rid; return rid
    def lookup(self, key): return self.keys.get(key)

class Gateway:
    """The tool gateway: the only path from a worker to the provider."""
    def __init__(self, provider, env, check_at_exec, policy_before_replay=False):
        self.p, self.env, self.check, self.policy_first = provider, env, check_at_exec, policy_before_replay
    @contract(pre=lambda self, key, amount: 0 < amount <= CAP_GBP and key.startswith("refund-"),
              post=lambda self, r, key, amount: not self.p.idempotent or sum(k == key for k, _ in self.p.payments) <= 1)
    def execute_refund(self, key, amount):
        replay = self.p.idempotent and self.p.lookup(key) is not None
        if self.policy_first or not replay:
            if self.check and self.env.approval != "granted": return ("refused", None)
        rid = self.p.pay(key, amount)
        if not replay: self.env.log(("paid", key, self.env.approval))
        return ("ok", rid)

class Env:
    def __init__(self, workers=2, idempotent=True, check_at_exec=True, reconcile_first=True, policy_before_replay=False,
                 max_dup=1, max_crash=1, max_partition=1):
        self.approval = "pending"; self.msgs = 1; self.ledger = set(); self.rejected = False
        self.dup = self.crashes = self.parts = 0; self.partitioned = False
        self.max_dup, self.max_crash, self.max_partition = max_dup, max_crash, max_partition
        self.reconcile = reconcile_first; self.events = []
        self.provider = Provider(idempotent); self.gw = Gateway(self.provider, self, check_at_exec, policy_before_replay)
        self.workers = ["idle"] * workers; self.key = "refund-C1"; self.amount = 180
    def log(self, e): self.events.append(e)
    # ---- environment
    def act(self, name):
        """Apply a named action if enabled. Returns True if it ran."""
        a, _, arg = name.partition("(")
        i = int(arg.rstrip(")").split(",")[0]) if arg else None
        lost = arg.endswith("True)") if arg else False
        if a == "Duplicate" and self.dup < self.max_dup: self.msgs += 1; self.dup += 1; return True
        if a in ("Grant", "Deny") and self.approval == "pending":
            self.approval = "granted" if a == "Grant" else "denied"; self.log(("approval", self.approval)); return True
        if a == "Expire" and self.approval in ("pending", "granted"): self.approval = "expired"; self.log(("approval", "expired")); return True
        if a == "Partition" and not self.partitioned and self.parts < self.max_partition: self.partitioned = True; self.parts += 1; return True
        if a == "Heal" and self.partitioned: self.partitioned = False; return True
        if a == "Terminated" and self.quiescent(): return True
        if i is None or i >= len(self.workers): return False
        st = self.workers[i]
        if a == "Claim" and st == "idle" and self.msgs > 0 and self.approval != "pending" and not (self.reconcile and self.partitioned):
            self.msgs -= 1
            if self.ledger or self.rejected: return True                       # inbox: already settled
            if self.reconcile and self.provider.lookup(self.key): self.workers[i] = "called"; return True
            if self.approval in ("denied", "expired"): self.rejected = True; self.log(("rejected",)); return True
            self.workers[i] = "claimed"; return True
        if a == "Call" and st == "claimed" and not self.partitioned:
            status, _ = self.gw.execute_refund(self.key, self.amount)
            if status == "refused": self.rejected = True; self.workers[i] = "idle"; self.log(("rejected",)); return True
            self.workers[i] = "claimed" if lost else "called"; return True
        if a == "Record" and st == "called":
            self.ledger.add(self.key); self.workers[i] = "idle"; self.log(("ledger", self.key)); return True
        if a == "Crash" and st != "idle" and self.crashes < self.max_crash:
            self.workers[i] = "idle"; self.msgs += 1; self.crashes += 1; return True
        return False
    def quiescent(self): return self.msgs == 0 and all(w == "idle" for w in self.workers) and self.approval != "pending"
    def actions(self):
        names = ["Duplicate", "Grant", "Deny", "Expire", "Partition", "Heal"]
        for i in range(len(self.workers)): names += [f"Claim({i})", f"Call({i},False)", f"Call({i},True)", f"Record({i})", f"Crash({i})"]
        return names
    def abstract(self):
        """Map the implementation's state onto the model's state tuple."""
        from .model import S
        return S(self.msgs, tuple(self.workers), self.approval, len(self.provider.payments), bool(self.provider.lookup(self.key)),
                 bool(self.ledger), self.rejected, any(e[0] == "paid" and e[2] != "granted" for e in self.events),
                 self.dup, self.crashes, self.parts, self.partitioned)
