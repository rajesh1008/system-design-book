"""Run every Chapter 20 integration experiment and print the recorded results as JSON.
Run: python3 -m integration.experiment   (from companion/designlab_definitive)"""
import json, random
from decimal import Decimal
from . import contracts, outbox, cdc, adapters, identity, process_mining as pm, registry, migration, itsm

def schema_evolution():
    v1 = {"refund_id": {"type": "string", "required": True}, "amount": {"type": "int", "required": True},
          "currency": {"type": "string", "required": True}}
    steps = {
        "v2 add optional channel with default": dict(v1, channel={"type": "string", "required": True, "default": "web"}),
        "v2 add required reason, no default": dict(v1, reason={"type": "string", "required": True}),
        "v2 widen amount int->long": dict(v1, amount={"type": "long", "required": True}),
        "v2 change amount int->string": dict(v1, amount={"type": "string", "required": True}),
        "v2 remove currency": {k: v for k, v in v1.items() if k != "currency"},
    }
    out = {}
    for name, v2 in steps.items():
        out[name] = {m: len(contracts.check(m, v2, [v1])) == 0 for m in ("BACKWARD", "FORWARD", "FULL")}
    return out

def unit_change(seed=2):
    rng = random.Random(seed)
    fares = [round(rng.uniform(80, 900), 2) for _ in range(500)]
    schema = {"refund_id": {"type": "string", "required": True}, "amount": {"type": "double", "required": True}}
    rules = {"amount_nonnegative": lambda r: r["amount"] >= 0, "amount_le_fare": lambda r: r["amount"] <= r["fare_paid"]}
    c = contracts.Contract(schema, rules, median_range=("amount", 50, 600), max_staleness_s=900)
    good = [{"refund_id": f"R{i}", "amount": round(f * 0.8, 2), "fare_paid": f, "emitted_at": 1000 + i} for i, f in enumerate(fares)]
    cents = [dict(r, amount=round(r["amount"] * 100)) for r in good]   # producer silently switches to cents
    return {"schema_check_on_cents_batch": contracts.check("FULL", schema, [schema]),
            "good_findings": len(c.validate_batch(good, now=1500)),
            "cents_rule_findings": sum(1 for f in c.validate_batch(cents, now=1500) if f[0] == "rule"),
            "cents_distribution_findings": [f[2] for f in c.validate_batch(cents, now=1500) if f[0] == "distribution"],
            "stale_findings": [f[2] for f in c.validate_batch(good, now=1000 + 499 + 1200) if f[0] == "freshness"]}

def outbox_table():
    rows = []
    for s in ("dual_write_commit_first", "dual_write_publish_first", "outbox"):
        for d in (False, True):
            rows.append(outbox.score(s, dedupe=d, consumer_crash_p=0.01))
    return rows

def adapters_demo():
    r = adapters.RefundRequest("RF2026081001", "QX7P2L", Decimal("412.50"), "USD", "SKD")
    j = adapters.ErpJournalAdapter().post(r)
    rec = adapters.MainframeAdapter().post(r)
    back = adapters.parse_mainframe(rec)
    acl = adapters.PssStatusACL()
    return {"journal_balanced": adapters.journal_balanced(j), "record_bytes": len(rec),
            "packed_amount_hex": adapters.pack_comp3(Decimal("412.50"), 9, 2).hex().upper(),
            "round_trip": str(back["RFND-AMT"]), "eligible_TK": acl.refund_eligible("TK"), "eligible_HK": acl.refund_eligible("HK")}

def identity_table():
    return {"safe": identity.exhaustive(identity.exchange_safe), "naive": identity.exhaustive(identity.exchange_naive),
            "exposure_s": {"ttl3600_scim900": identity.deprovision_exposure(3600, 900),
                           "ttl300_scim900": identity.deprovision_exposure(300, 900),
                           "ttl300_scim900_introspect": identity.deprovision_exposure(300, 900, True)}}

def mining():
    log = pm.generate()
    v = pm.variants(log)
    return {"cases": len(log), "variants": len(v), "top3_share": round(sum(c for _, c in v.most_common(3)) / len(log), 3),
            "rework_share": round(pm.rework_share(log), 3), "fitness": round(pm.fitness(log), 3),
            "dfg_edges": len(pm.dfg(log)), "candidates_top5": pm.automation_candidates(log)[:5]}

def registry_demo():
    caps = {"refund-eligibility": {"version": "2.3.0"}, "fare-rules": {"version": "1.4.1"},
            "customer-profile": {"version": "3.0.0", "data_classes": ["restricted"]}}
    base = {"agent_id": "loyalty-goodwill", "owner_team": "loyalty-eng", "exposes": ["goodwill-credit"],
            "consumes": {"refund-eligibility": "2.1"}, "data_classes": ["internal"], "autonomy": "bounded",
            "evaluation": {"date": 100, "pass_rate_lower_95": 0.93, "gate": 0.90}}
    cases = {"ok": base, "stale evidence": dict(base, evaluation=dict(base["evaluation"], date=40)),
             "major mismatch": dict(base, consumes={"refund-eligibility": "1.9"}),
             "restricted data": dict(base, consumes={"customer-profile": "3.0"}),
             "autonomy over evidence": dict(base, autonomy="unattended", evaluation=dict(base["evaluation"], pass_rate_lower_95=0.86))}
    return {k: registry.problems(v, caps, today=110) for k, v in cases.items()}

def migration_demo():
    r = migration.shadow()
    return {"shadow": {k: (round(v, 4) if isinstance(v, float) else [round(x, 4) for x in v] if isinstance(v, tuple) else v) for k, v in r.items()},
            "promote": migration.promote(r), "cases_needed_0.96_vs_0.94": migration.cases_needed(0.96, 0.94),
            "cases_needed_0.95_vs_0.94": migration.cases_needed(0.95, 0.94)}

def itsm_demo():
    a = {"restart-worker-pod"}
    cs = {"restart one pod": {"template": "restart-worker-pod", "blast_radius": 1},
          "restart five pods": {"template": "restart-worker-pod", "blast_radius": 5},
          "rotate cert (unregistered)": {"template": "rotate-gateway-cert", "blast_radius": 1},
          "raise refund cap": {"impact": "high", "likelihood": "medium"},
          "emergency rollback": {"emergency": True}}
    out = {k: itsm.decide(v, a) for k, v in cs.items()}
    out["restart one pod in freeze"] = itsm.decide(cs["restart one pod"], a, freeze=True)
    return out

def cdc_demo():
    return {f"interval_{i}": cdc.compare(interval=i) for i in (1.0, 10.0, 60.0)}

if __name__ == "__main__":
    res = {"schema_evolution": schema_evolution(), "unit_change": unit_change(), "outbox": outbox_table(),
           "cdc": cdc_demo(), "adapters": adapters_demo(), "identity": identity_table(), "mining": mining(),
           "registry": registry_demo(), "migration": migration_demo(), "itsm": itsm_demo()}
    print(json.dumps(res, indent=1, default=str))
