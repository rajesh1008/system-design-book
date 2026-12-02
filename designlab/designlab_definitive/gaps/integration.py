"""Chapter 20 gap lab: business-process models with conformance checking of agent traces, and UI automation (RPA)
against API integration with an agent fallback. Synthetic; seeded; standard library only. Rates are assumptions."""
import random

# a purchase-to-pay process as a small Petri-net-like model: allowed successors of each activity
MODEL = {"start": {"receive_invoice"}, "receive_invoice": {"match_po"}, "match_po": {"three_way_match", "request_receipt"},
         "request_receipt": {"three_way_match"}, "three_way_match": {"approve", "dispute"}, "dispute": {"match_po"},
         "approve": {"schedule_payment"}, "schedule_payment": {"end"}}

def conforms(trace):
    prev = "start"
    for a in trace + ["end"]:
        if a not in MODEL.get(prev, set()): return False, prev, a
        prev = a
    return True, None, None

def agent_traces(n=3000, seed=2020, p_skip=0.03, p_reorder=0.02):
    rng = random.Random(seed); out = []
    for _ in range(n):
        t = ["receive_invoice", "match_po"] + (["request_receipt"] if rng.random() < 0.3 else []) + ["three_way_match"]
        if rng.random() < 0.1: t += ["dispute", "match_po", "three_way_match"]
        t += ["approve", "schedule_payment"]; kind = "ok"
        if rng.random() < p_skip: t.remove("three_way_match"); kind = "skipped control"
        elif rng.random() < p_reorder: i = t.index("approve"); t[i], t[i + 1] = t[i + 1], t[i]; kind = "paid before approval"
        out.append((t, kind))
    return out

def conformance_study():
    tr = agent_traces(); res = {}
    for t, kind in tr:
        ok, a, b = conforms(t); r = res.setdefault(kind, [0, 0]); r[0] += 1; r[1] += not ok
    return {k: {"traces": v[0], "flagged_nonconforming": v[1]} for k, v in res.items()}

def automation(months=12, seed=2021, ui_changes_per_month=1.5, api_breaking_per_year=0.5, agent_recovery=0.7, fix_days=5):
    """Days a month-end integration is broken. RPA breaks on UI changes until fixed; a versioned API breaks only on
    deprecations announced in advance; an agent over the UI recovers some UI changes itself (assumed 70%) but every
    agent action is verified against the system of record."""
    rng = random.Random(seed); days = months * 30; out = {"RPA on UI": 0, "agent on UI with verification": 0, "versioned API": 0}
    for d in range(days):
        if rng.random() < ui_changes_per_month / 30:
            out["RPA on UI"] += fix_days
            if rng.random() > agent_recovery: out["agent on UI with verification"] += fix_days
        if rng.random() < api_breaking_per_year / 365: out["versioned API"] += 0   # announced deprecation: migrated before the change
    return {k + " (broken days per year)": v for k, v in out.items()}

def experiment():
    return {"conformance": conformance_study(), "automation_breakage": automation()}
