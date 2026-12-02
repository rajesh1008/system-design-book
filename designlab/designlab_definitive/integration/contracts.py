"""Schema evolution compatibility (registry-style modes) and data-contract checks beyond the schema.

A schema is {field: {"type": str, "required": bool, "default": any}}. Types: "string", "int", "long",
"double", "boolean". Promotions a reader may apply: int->long, int->double, long->double.
"""
import statistics

PROMOTE = {("int", "long"), ("int", "double"), ("long", "double")}

def can_read(reader, writer):
    """Return a list of problems when data written with `writer` is read with `reader` (empty = compatible)."""
    problems = []
    for name, f in reader.items():
        if name in writer:
            wt, rt = writer[name]["type"], f["type"]
            if wt != rt and (wt, rt) not in PROMOTE:
                problems.append(f"{name}: writer {wt} cannot be read as {rt}")
        elif f.get("required", False) and "default" not in f:
            problems.append(f"{name}: required in reader, absent in writer, no default")
    return problems

def check(mode, new, history):
    """mode in BACKWARD, FORWARD, FULL and *_TRANSITIVE, NONE. history: older schemas, oldest first."""
    if mode == "NONE" or not history:
        return []
    olds = history if mode.endswith("_TRANSITIVE") else history[-1:]
    base = mode.replace("_TRANSITIVE", "")
    out = []
    for i, old in enumerate(olds):
        if base in ("BACKWARD", "FULL"):
            out += [f"backward vs v{i}: {p}" for p in can_read(new, old)]
        if base in ("FORWARD", "FULL"):
            out += [f"forward vs v{i}: {p}" for p in can_read(old, new)]
    return out

# --- CloudEvents 1.0 envelope (required context attributes: id, source, specversion, type)
def cloudevent_problems(ev):
    p = [f"missing {k}" for k in ("id", "source", "specversion", "type") if not ev.get(k)]
    if ev.get("specversion") not in (None, "1.0"):
        p.append("specversion must be 1.0")
    return p

# --- Data contract: schema + semantic rules + distribution expectations + freshness
class Contract:
    def __init__(self, schema, rules, median_range=None, max_staleness_s=None):
        self.schema, self.rules, self.median_range, self.max_staleness_s = schema, rules, median_range, max_staleness_s

    def validate_batch(self, rows, now=None):
        findings = []
        for i, r in enumerate(rows):
            for name, f in self.schema.items():
                if f.get("required") and name not in r:
                    findings.append(("schema", i, f"missing {name}"))
            for rule_name, fn in self.rules.items():
                if not fn(r):
                    findings.append(("rule", i, rule_name))
        if self.median_range and rows:
            field, lo, hi = self.median_range
            m = statistics.median(r[field] for r in rows if field in r)
            if not lo <= m <= hi:
                findings.append(("distribution", None, f"median {field}={m} outside [{lo},{hi}]"))
        if self.max_staleness_s is not None and rows and now is not None:
            newest = max(r["emitted_at"] for r in rows)
            if now - newest > self.max_staleness_s:
                findings.append(("freshness", None, f"newest record {now - newest}s old"))
        return findings
