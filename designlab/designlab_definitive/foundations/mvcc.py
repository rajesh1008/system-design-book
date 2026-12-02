"""A small multiversion store for teaching isolation anomalies.

Deterministic simulation, standard library only. It is not a database: it
models just enough of snapshot reads, first-committer-wins and read-set
validation to make lost updates and write skew reproducible in a test.
"""
from dataclasses import dataclass, field

class SerializationFailure(Exception):
    """Raised at commit when the chosen isolation level must abort."""

@dataclass
class Version:
    value: object
    commit_ts: int

@dataclass
class Txn:
    tid: int
    start_ts: int
    level: str
    writes: dict = field(default_factory=dict)
    reads: set = field(default_factory=set)          # keys read
    predicates: list = field(default_factory=list)   # (prefix, keys seen)
    done: bool = False

class Store:
    LEVELS = ("read_committed", "snapshot", "serializable")

    def __init__(self):
        self.data = {}        # key -> list[Version], ascending commit_ts
        self.clock = 0
        self.next_tid = 1
        self.commit_log = []  # (commit_ts, tid, keys written)

    # -- transaction lifecycle ------------------------------------------
    def begin(self, level="snapshot"):
        if level not in self.LEVELS:
            raise ValueError(level)
        t = Txn(self.next_tid, self.clock, level)
        self.next_tid += 1
        return t

    def _visible(self, key, ts):
        for v in reversed(self.data.get(key, [])):
            if v.commit_ts <= ts:
                return v
        return None

    def _read_ts(self, t):
        # Read committed sees the latest committed version at each read.
        return self.clock if t.level == "read_committed" else t.start_ts

    def get(self, t, key, default=None):
        if key in t.writes:
            return t.writes[key]
        t.reads.add(key)
        v = self._visible(key, self._read_ts(t))
        return default if v is None or v.value is None else v.value

    def scan(self, t, prefix):
        ts = self._read_ts(t)
        keys = sorted(k for k in self.data if k.startswith(prefix)
                      and self._visible(k, ts) is not None
                      and self._visible(k, ts).value is not None)
        keys = sorted(set(keys) | {k for k in t.writes if k.startswith(prefix)})
        t.predicates.append((prefix, frozenset(keys)))
        t.reads.update(keys)
        return {k: self.get(t, k) for k in keys}

    def put(self, t, key, value):
        t.writes[key] = value

    def _written_since(self, keys, ts):
        return {k for (cts, _, ws) in self.commit_log if cts > ts for k in ws if k in keys}

    def commit(self, t):
        if t.done:
            raise RuntimeError("transaction already finished")
        if t.level in ("snapshot", "serializable"):
            # First committer wins on write-write conflicts.
            if self._written_since(set(t.writes), t.start_ts):
                t.done = True
                raise SerializationFailure(f"T{t.tid}: write-write conflict")
        if t.level == "serializable":
            # Optimistic validation: anything we read, or any predicate we
            # scanned, must be unchanged since our snapshot.
            if self._written_since(t.reads, t.start_ts):
                t.done = True
                raise SerializationFailure(f"T{t.tid}: read set changed")
            for prefix, _seen in t.predicates:
                for (cts, _, ws) in self.commit_log:
                    if cts > t.start_ts and any(k.startswith(prefix) for k in ws):
                        t.done = True
                        raise SerializationFailure(f"T{t.tid}: phantom on {prefix}")
        self.clock += 1
        for k, v in t.writes.items():
            self.data.setdefault(k, []).append(Version(v, self.clock))
        self.commit_log.append((self.clock, t.tid, frozenset(t.writes)))
        t.done = True
        return self.clock

    def committed(self, key):
        v = self._visible(key, self.clock)
        return None if v is None else v.value
