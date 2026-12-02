"""Lamport and vector clocks for ordering approvals and revocations."""

class Lamport:
    def __init__(self): self.t = 0
    def tick(self): self.t += 1; return self.t
    def recv(self, other): self.t = max(self.t, other) + 1; return self.t

def vc_merge(a, b): return {k: max(a.get(k, 0), b.get(k, 0)) for k in set(a) | set(b)}
def vc_leq(a, b): return all(a.get(k, 0) <= b.get(k, 0) for k in set(a) | set(b))
def vc_relation(a, b):
    if a == b: return "equal"
    if vc_leq(a, b): return "before"
    if vc_leq(b, a): return "after"
    return "concurrent"

def approval_vs_revocation():
    """Approver grants on node P; administrator revokes the approver's role on node Q without having seen the grant."""
    grant = {"P": 1}
    revoke = {"Q": 1}
    executor_view = vc_merge(grant, revoke)
    return vc_relation(grant, revoke), executor_view
