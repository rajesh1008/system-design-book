"""Chapter 26 gap lab: edge deployment and disconnected operation. Intermittent links, a cached policy with a TTL,
risk-tiered offline actions, and offline merges with last-writer-wins against a PN-counter CRDT.
Synthetic; seeded; standard library only. Outage and revocation rates are assumptions."""
import random

def link(rng, hours, p_fail=0.02, p_recover=0.05):
    up = True; out = []
    for _ in range(hours):
        up = (rng.random() > p_fail) if up else (rng.random() < p_recover); out.append(up)
    return out

def offline_policy(ttl_h, days=60, seed=2626, p_revoke_per_day=0.5, actions_per_h=20, high_risk=0.1):
    """Each hour the site issues actions. Online: checked live. Offline: low-risk actions use the cached policy if it is
    younger than ttl_h; high-risk actions queue for when the link returns. A revocation made centrally while the site
    is offline is invisible to it until it reconnects."""
    rng = random.Random(seed); up = link(rng, days * 24); fetched = 0; revoked_at = None; r = {"done_local": 0, "queued": 0, "denied_stale": 0, "acted_after_revocation": 0}
    for h, u in enumerate(up):
        if rng.random() < p_revoke_per_day / 24: revoked_at = h
        if u: fetched = h
        for _ in range(actions_per_h):
            risky = rng.random() < high_risk
            if u: r["done_local"] += 1; continue
            if risky: r["queued"] += 1; continue
            if h - fetched > ttl_h: r["denied_stale"] += 1; continue
            r["done_local"] += 1; r["acted_after_revocation"] += revoked_at is not None and fetched < revoked_at <= h
    r["offline_hours"] = up.count(False); return r

def merge_study(days=30, seed=2627, sites=3):
    """Stock of one SKU decremented at several sites while partitioned. LWW keeps one site's value and loses others'
    decrements; a PN-counter (per-site increments and decrements) merges exactly."""
    rng = random.Random(seed); true = 10000; lww_err = []; pn = {s: [0, 0] for s in range(sites)}; lww = (0, true)
    for d in range(days):
        local = {s: true for s in range(sites)}; dec = {s: rng.randint(20, 80) for s in range(sites)}
        for s in range(sites): local[s] -= dec[s]; pn[s][1] += dec[s]
        true -= sum(dec.values())
        lww = max(((d * 10 + s, local[s]) for s in range(sites)))
        lww_err.append(lww[1] - true)
    pn_val = 10000 - sum(v[1] for v in pn.values())
    return {"true_stock_after_30_days": true, "pn_counter": pn_val, "lww_overstatement_mean_per_day": round(sum(lww_err) / len(lww_err), 1),
            "lww_overstatement_last_day": lww_err[-1]}

def experiment():
    return {"offline_policy_by_ttl": {f"ttl {t} h": offline_policy(t) for t in (1, 6, 24, 72)}, "offline_merge": merge_study()}
