"""Step 19: multi-region failure recovery for the workflow store, with epochs, fencing and idempotent effects.

Region A is primary and commits workflow steps to its log; the log is replicated to region B either
asynchronously (lag drawn per entry) or synchronously (a commit waits for B). Each workflow has four steps;
step 3 calls the payment provider with an idempotency key. At a random time region A is PARTITIONED, not
crashed: it keeps running for a while and may keep calling the provider. B detects the failure after missed
health checks, promotes itself with epoch+1, and resumes every workflow from its own copy of the log.
All rates and times are STATED ASSUMPTIONS. Measured per trial:
  RPO  - committed steps lost (in A's log, not in B's at promotion);
  RTO  - seconds from the partition until B resumes work;
  duplicate refunds - provider effects applied twice for one workflow;
  stale-primary calls accepted - provider calls from A (epoch 1) after B's promotion that the provider
  processed. Idempotency makes an exact repeat harmless; only fencing stops a stale primary's DIFFERENT
  request (a changed amount, a cancellation) from being processed.
Variants: replication async|sync; provider idempotency keys on|off; epoch fencing at the provider on|off.
"""
import random

STEP_S, LAG_MEAN_S, SYNC_RTT_S = 2.0, 1.5, 0.07
HC_PERIOD_S, HC_MISSES, PROMOTE_S = 5.0, 3, 20.0
A_KEEPS_RUNNING_S = 40.0      # how long the partitioned primary keeps working before it notices it is isolated

def trial(rng, repl="async", idem=True, fence=True, n_wf=200):
    t_fail = rng.uniform(60, 240)
    step_s = STEP_S + (SYNC_RTT_S if repl == "sync" else 0)
    detect = t_fail + HC_PERIOD_S * HC_MISSES + rng.uniform(0, HC_PERIOD_S)
    promote = detect + PROMOTE_S
    log_a, log_b_at, calls = [], {}, []          # calls: (time, order, workflow, epoch)
    for wf in range(n_wf):                       # workflows start every second on the primary
        for step in range(4):
            t = wf * 1.0 + (step + 1) * step_s
            if t >= t_fail + A_KEEPS_RUNNING_S: break        # A finally notices it is isolated and stops
            if step == 2: calls.append((t, 0, wf, 1))         # A can still reach the provider while partitioned
            if t < t_fail:                                    # after the partition nothing replicates to B
                log_a.append((wf, step))
                log_b_at[(wf, step)] = t if repl == "sync" else t + rng.expovariate(1 / LAG_MEAN_S)
    in_b = {k for k, tb in log_b_at.items() if tb <= t_fail}
    rpo = sum(k not in in_b for k in log_a)
    last = {}
    for wf, st in in_b: last[wf] = max(last.get(wf, -1), st)
    for wf in range(n_wf):                       # B resumes from ITS log: re-runs the refund step if it has no record
        if last.get(wf, -1) < 2: calls.append((promote, 1, wf, 2))
    seen, top_epoch, applied = {}, 1, 0
    dup = stale_accepted = stale_rejected = 0
    for t, _, wf, ep in sorted(calls):
        if fence and ep < top_epoch: stale_rejected += 1; continue
        top_epoch = max(top_epoch, ep)
        if ep < top_epoch or (ep == 1 and t >= promote): stale_accepted += 1
        if idem and wf in seen: continue
        if wf in seen: dup += 1
        seen[wf] = seen.get(wf, 0) + 1
    return {"rpo_steps": rpo, "rto_s": promote - t_fail, "dup": dup, "stale_accepted": stale_accepted, "stale_rejected": stale_rejected}

def run(trials=300, seed=1919):
    out = {}
    for repl in ("async", "sync"):
        for idem, fence in ((False, False), (True, False), (True, True)):
            rng = random.Random(seed); rows = [trial(rng, repl, idem, fence) for _ in range(trials)]
            m = lambda k: round(sum(r[k] for r in rows) / trials, 2)
            out[f"{repl},idem={'on' if idem else 'off'},fence={'on' if fence else 'off'}"] = {
                "mean_rpo_steps": m("rpo_steps"), "max_rpo_steps": max(r["rpo_steps"] for r in rows),
                "mean_rto_s": m("rto_s"), "mean_duplicate_refunds": m("dup"), "mean_stale_primary_calls_accepted": m("stale_accepted"),
                "mean_stale_primary_calls_rejected": m("stale_rejected")}
    return out
