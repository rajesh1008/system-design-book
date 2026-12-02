"""Tool-call correctness: exact string match against a structured, normalized comparison.

An expected call and a produced call are compared on (1) tool name, (2) schema validity of arguments,
(3) argument values after normalization (dates, amounts, case, whitespace), ignoring argument order and
optional arguments left at their defaults.
"""
import json, re
from datetime import date

SCHEMA = {"change_flight": {"required": {"booking": str, "flight": str, "date": str}, "optional": {"cabin": ("economy", "economy")}},
          "refund": {"required": {"booking": str, "amount": str}, "optional": {"currency": ("USD", "USD")}}}

def norm_value(k, v):
    if k == "date":
        for pat in (r"^(\d{4})-(\d{2})-(\d{2})$", r"^(\d{2})/(\d{2})/(\d{4})$"):
            m = re.match(pat, v.strip())
            if m:
                g = m.groups(); y, mo, d = (g if len(g[0]) == 4 else (g[2], g[0], g[1]))
                return date(int(y), int(mo), int(d)).isoformat()
        return None
    if k == "amount":
        try: return f"{float(str(v).replace(',', '').replace('$', '')):.2f}"
        except ValueError: return None
    return str(v).strip().upper()

def check(expected, produced):
    """Returns (verdict, reason)."""
    if produced.get("name") != expected["name"]: return False, "wrong tool"
    sch = SCHEMA[produced["name"]]; args = dict(produced.get("arguments", {}))
    for k, typ in sch["required"].items():
        if k not in args: return False, f"missing {k}"
        if not isinstance(args[k], typ): return False, f"type of {k}"
    unknown = set(args) - set(sch["required"]) - set(sch["optional"])
    if unknown: return False, f"unknown argument {sorted(unknown)[0]}"
    for k, (default, _) in sch["optional"].items(): args.setdefault(k, default)
    exp = dict(expected["arguments"])
    for k, (default, _) in sch["optional"].items(): exp.setdefault(k, default)
    for k in exp:
        a, b = norm_value(k, str(exp[k])), norm_value(k, str(args[k]))
        if a is None or b is None or a != b: return False, f"value of {k}"
    return True, "ok"

CASES = [
    # (expected, produced, truly_correct)
    ({"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03"}},
     {"name": "change_flight", "arguments": {"flight": "LS214", "booking": "LS7Q2K", "date": "2026-06-03"}}, True),
    ({"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03"}},
     {"name": "change_flight", "arguments": {"booking": "ls7q2k", "flight": "LS214", "date": "06/03/2026", "cabin": "economy"}}, True),
    ({"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "412.00"}},
     {"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "$412", "currency": "USD"}}, True),
    ({"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "412.00"}},
     {"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "421.00"}}, False),
    ({"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03"}},
     {"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-03-06"}}, False),
    ({"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03"}},
     {"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03", "waive_fee": True}}, False),
    ({"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "412.00"}},
     {"name": "change_flight", "arguments": {"booking": "LS7Q2K", "flight": "LS214", "date": "2026-06-03"}}, False),
    ({"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "412.00"}},
     {"name": "refund", "arguments": {"booking": "LS7Q2K", "amount": "412.00", "currency": "EUR"}}, False),
]

def score():
    exact = struct = 0; rows = []
    for exp, prod, truth in CASES:
        e = json.dumps(exp, sort_keys=True) == json.dumps(prod, sort_keys=True)
        s, why = check(exp, prod)
        exact += e == truth; struct += s == truth; rows.append((truth, e, s, why))
    return {"cases": len(CASES), "exact_match_agrees_with_truth": exact, "structured_agrees_with_truth": struct, "rows": rows}
