"""Step 14: the human approval and escalation service.

Requests arrive with an evidence packet. The service rejects incomplete packets at submission, blocks
self-approval, requires two distinct approvers above a value threshold (four eyes), escalates a request not
picked up within its SLA to an on-call lead, and DENIES BY DEFAULT if the lead does not act in time. Every
decision is appended to a hash-chained audit log. Arrival rates, handling times and SLAs are STATED
ASSUMPTIONS. Queueing is simulated and compared with the Erlang C formula from interaction.workload.
"""
import hashlib, html, json, math, random
from interaction.workload import service_level

REQUIRED = ("case_id", "requester", "action", "amount_gbp", "policy_rule", "evidence", "plan_hash")
FOUR_EYES_ABOVE = 1000
SLA_MIN, LEAD_SLA_MIN = 15.0, 15.0

class Audit:
    def __init__(self): self.rows = []; self.head = "0" * 64
    def append(self, rec):
        body = json.dumps(rec, sort_keys=True); h = hashlib.sha256((self.head + body).encode()).hexdigest()
        self.rows.append((body, h)); self.head = h
    def verify(self):
        head = "0" * 64
        for body, h in self.rows:
            if hashlib.sha256((head + body).encode()).hexdigest() != h: return False
            head = h
        return True

def admit(packet):
    missing = [k for k in REQUIRED if not packet.get(k)]
    return (not missing), missing

def decide(packet, approvals):
    """approvals: list of (approver, verdict). Returns (decision, reason)."""
    who = [a for a, v in approvals if v == "approve"]
    if packet["requester"] in [a for a, _ in approvals]: return "rejected", "self-approval blocked"
    if any(v == "deny" for _, v in approvals): return "denied", "denied by reviewer"
    need = 2 if packet["amount_gbp"] > FOUR_EYES_ABOVE else 1
    if len(set(who)) < need: return "pending", f"needs {need} distinct approvers"
    return "approved", f"{len(set(who))} approver(s)"

def simulate(lam_per_h=12.0, reviewers=3, aht_min=8.0, hours=2000, seed=1414, p_lead_acts=0.85, lead_aht_min=10.0):
    """Multi-server FIFO queue in minutes. Returns shares decided by reviewers in SLA, escalated, default-denied."""
    rng = random.Random(seed); t = 0.0; free = [0.0] * reviewers; n = in_sla = escalated = denied = 0; waits = []
    while t < hours * 60:
        t += rng.expovariate(lam_per_h / 60); n += 1
        i = min(range(reviewers), key=lambda k: free[k]); start = max(t, free[i]); wait = start - t; waits.append(wait)
        if wait <= SLA_MIN:
            in_sla += 1; free[i] = start + rng.expovariate(1 / aht_min)
        else:
            escalated += 1       # the lead takes it; the reviewer queue still drains the item if the lead does not act
            if rng.random() >= p_lead_acts: denied += 1
            # the item leaves the reviewer queue at the SLA boundary and consumes no reviewer time (reneging)
    waits.sort()
    return {"requests": n, "decided_in_sla": round(in_sla / n, 4), "escalated": round(escalated / n, 4),
            "default_denied": round(denied / n, 4), "p95_wait_min": round(waits[int(.95 * n)], 1),
            "erlang_c_service_level": round(service_level(reviewers, lam_per_h, aht_min, SLA_MIN), 4)}

def staffing(lams=(12.0, 18.0), cs=(2, 3, 4)):
    return {f"lam={l}/h,c={c}": simulate(l, c) for l in lams for c in cs if l / 60 * 8.0 < c}

def invariants(seed=1415, n=5000):
    """Random requests and approval sequences; checks the service's rules hold on every one."""
    rng = random.Random(seed); audit = Audit(); people = ["ana", "ben", "chen", "dev", "eli"]; bad = 0; counts = {}
    for k in range(n):
        p = {"case_id": f"C{k}", "requester": rng.choice(people), "action": "refund", "amount_gbp": rng.choice([120, 480, 1500, 4000]),
             "policy_rule": "R-REFUND-7", "evidence": ["fare rules", "ticket record"], "plan_hash": f"{k:08x}"}
        if rng.random() < 0.05: p.pop(rng.choice(REQUIRED))
        ok, missing = admit(p)
        if not ok: counts["rejected_incomplete"] = counts.get("rejected_incomplete", 0) + 1; audit.append({"case": p.get("case_id"), "decision": "incomplete", "missing": missing}); continue
        others = [x for x in people if x != p["requester"]]
        approvals = [(p["requester"] if rng.random() < 0.03 else rng.choice(others), rng.choice(["approve"] * 9 + ["deny"])) for _ in range(rng.randint(1, 3))]
        d, why = decide(p, approvals); counts[d] = counts.get(d, 0) + 1
        approvers = {a for a, v in approvals if v == "approve"}
        if d == "approved" and (p["requester"] in approvers or (p["amount_gbp"] > FOUR_EYES_ABOVE and len(approvers) < 2)): bad += 1
        audit.append({"case": p["case_id"], "decision": d, "why": why, "by": sorted(a for a, _ in approvals)})
    tamper = Audit(); tamper.rows = list(audit.rows); k = next(i for i, (b, _) in enumerate(audit.rows) if '"approved"' in b)
    body, h = tamper.rows[k]; tamper.rows[k] = (body.replace('"approved"', '"denied"'), h)
    return {"requests": n, "outcomes": dict(sorted(counts.items())), "rule_violations": bad, "audit_chain_ok": audit.verify(),
            "tampered_chain_detected": not tamper.verify()}

def card_html(p, decision="pending"):
    """The approval card a reviewer sees: what, why, evidence, what happens on approve, deny or timeout."""
    e = html.escape
    items = "".join(f"<li>{e(x)}</li>" for x in p["evidence"])
    eyes = "Two distinct approvers required" if p["amount_gbp"] > FOUR_EYES_ABOVE else "One approver required"
    return (f'<article class="approval-card"><h2>{e(p["action"]).title()} £{p["amount_gbp"]:,} for {e(p["case_id"])}</h2>'
            f'<p><strong>Rule:</strong> {e(p["policy_rule"])} · <strong>Requested by:</strong> {e(p["requester"])} · '
            f'<strong>{eyes}</strong></p><h3>Evidence</h3><ul>{items}</ul>'
            f'<p><strong>Plan hash:</strong> <code>{e(p["plan_hash"])}</code> (approval binds to this plan only)</p>'
            f'<p><strong>If no one acts in {int(SLA_MIN)} minutes</strong> the on-call lead is paged; after a further '
            f'{int(LEAD_SLA_MIN)} minutes the request is <strong>denied by default</strong> and the customer is told.</p>'
            f'<p>Status: <strong>{e(decision)}</strong></p>'
            f'<form><button name="v" value="approve">Approve</button> <button name="v" value="deny">Deny</button> '
            f'<label>Reason <input name="why" required/></label></form></article>')
