"""Lakeshore scenarios that show why the isolation level is an agent-design choice."""
from .mvcc import Store, SerializationFailure

CAP_GBP = 500  # per-case goodwill cap, hypothetical policy value

def lost_update(level):
    """Two workers add a 40 GBP and a 60 GBP credit to one balance by read-modify-write."""
    s = Store(); t0 = s.begin(level); s.put(t0, "credit:C1", 100); s.commit(t0)
    a, b = s.begin(level), s.begin(level)
    va = s.get(a, "credit:C1"); vb = s.get(b, "credit:C1")
    s.put(a, "credit:C1", va + 40); s.put(b, "credit:C1", vb + 60)
    outcome = []
    for t in (a, b):
        try: s.commit(t); outcome.append("commit")
        except SerializationFailure: outcome.append("abort")
    return s.committed("credit:C1"), outcome

def write_skew(level, first=300, second=300):
    """Two agents each check the case total is within the cap, then insert their own approval row."""
    s = Store()
    a, b = s.begin(level), s.begin(level)
    out = []
    for t, amt, name in ((a, first, "A"), (b, second, "B")):
        total = sum(s.scan(t, "approval:C1:").values())
        if total + amt <= CAP_GBP:
            s.put(t, f"approval:C1:{name}", amt)
    for t in (a, b):
        try: s.commit(t); out.append("commit")
        except SerializationFailure: out.append("abort")
    chk = s.begin("snapshot")
    return sum(s.scan(chk, "approval:C1:").values()), out

def materialised_conflict(level, first=300, second=300):
    """Same business rule, but every approval also updates one per-case budget row."""
    s = Store(); t0 = s.begin(level); s.put(t0, "budget:C1", 0); s.commit(t0)
    a, b = s.begin(level), s.begin(level)
    for t, amt, name in ((a, first, "A"), (b, second, "B")):
        used = s.get(t, "budget:C1")
        if used + amt <= CAP_GBP:
            s.put(t, "budget:C1", used + amt)
            s.put(t, f"approval:C1:{name}", amt)
    out = []
    for t in (a, b):
        try: s.commit(t); out.append("commit")
        except SerializationFailure: out.append("abort")
    chk = s.begin("snapshot")
    return s.committed("budget:C1"), sum(s.scan(chk, "approval:C1:").values()), out

if __name__ == "__main__":
    for lvl in Store.LEVELS:
        print(f"{lvl:15s} lost_update={lost_update(lvl)} write_skew={write_skew(lvl)} materialised={materialised_conflict(lvl)}")
