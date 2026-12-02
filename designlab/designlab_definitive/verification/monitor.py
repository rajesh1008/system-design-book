"""Runtime verification: an online monitor over the workflow's event stream."""
class Monitor:
    def __init__(self): self.approval = "pending"; self.paid = {}; self.ledger = set(); self.rejected = False; self.violations = []
    def observe(self, e):
        kind = e[0]
        if kind == "approval": self.approval = e[1]
        elif kind == "paid":
            key = e[1]
            if self.approval != "granted": self.violations.append(f"payment for {key} while approval {self.approval}")
            self.paid[key] = self.paid.get(key, 0) + 1
            if self.paid[key] > 1: self.violations.append(f"second payment for {key}")
        elif kind == "ledger": self.ledger.add(e[1])
        elif kind == "rejected": self.rejected = True
        elif kind == "quiescent":
            missing = set(self.paid) - self.ledger
            if missing: self.violations.append(f"settled with unrecorded payment {sorted(missing)}")
            if self.paid and self.rejected: self.violations.append("case closed as rejected after money moved")
        return not self.violations
