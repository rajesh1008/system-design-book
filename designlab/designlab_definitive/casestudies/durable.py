"""Case study 16: a multi-region durable agent execution engine. Workflow histories replicate asynchronously from
the active region; on a regional failure the standby takes over from its replica. Measures re-executed steps and
duplicate external effects under three protections: none, idempotency keys plus fencing tokens, and keys plus
fencing plus a reconciliation read and a lease wait for targets that cannot deduplicate.
Synthetic; seeded; standard library only. Every input is an assumption."""
import random

def estimates(workflows_per_day=2_000_000, steps=12, events_per_step=3, bytes_per_event=1500, retention_days=30):
    ev = workflows_per_day * steps * events_per_step
    return {"history_events_per_day": ev, "events_per_s_mean": round(ev / 86400), "events_per_s_peak_x3": round(3 * ev / 86400),
            "history_TB_retained": round(ev * bytes_per_event * retention_days / 1e12, 1),
            "replication_MB_per_s_peak": round(3 * ev / 86400 * bytes_per_event / 1e6, 1)}

def failover(seed=1601, inflight=20000, steps=12, lags=(0.5, 5, 30), step_s=20, p_effect=0.4, p_no_dedupe=0.15,
             p_zombie=0.02, p_reconcile_miss=0.05, detect_s=60, promote_s=30, lease_s=30):
    """Steps completed in the last `lag` seconds before the failure are missing from the standby's replica and are
    re-executed. A re-executed effect is a duplicate unless the target deduplicates on the idempotency key (assumed
    85% of targets do). A zombie worker (partitioned, not dead; 2% of workflows) finishes its current step after the
    standby has resumed it; fencing stops it only at targets that check the token. The full protection adds a
    reconciliation read before re-executing an effect at a non-deduplicating target, and makes the standby wait for
    the old worker's lease to expire before resuming. The reconciliation read misses an effect that is still in flight
    at the target 5% of the time (assumed)."""
    out = {}
    for lag in lags:
        rng = random.Random(seed); r = {"steps_reexecuted": 0, "none": 0, "keys_and_fencing": 0, "full": 0}
        for _ in range(inflight):
            for t in (rng.uniform(0, step_s * steps) for _ in range(rng.randint(1, steps))):
                if step_s * steps - t < lag:
                    r["steps_reexecuted"] += 1
                    if rng.random() < p_effect:
                        r["none"] += 1
                        if rng.random() < p_no_dedupe: r["keys_and_fencing"] += 1; r["full"] += rng.random() < p_reconcile_miss
            if rng.random() < p_zombie and rng.random() < p_effect:
                r["none"] += 1
                if rng.random() < p_no_dedupe: r["keys_and_fencing"] += 1   # the lease wait stops zombies at every target
        out[f"lag {lag} s"] = {"steps_reexecuted": r["steps_reexecuted"], "duplicate_effects": {"no protection": r["none"],
                               "keys + fencing": r["keys_and_fencing"], "keys + fencing + reconcile + lease wait": r["full"]}}
    out["recovery_time_s"] = {"keys + fencing": detect_s + promote_s, "with lease wait": detect_s + promote_s + max(0, lease_s - detect_s)}
    return out

def experiment():
    return {"estimates": estimates(), "failover": failover()}
