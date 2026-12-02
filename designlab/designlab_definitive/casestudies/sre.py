"""Case study 8: an SRE agent with bounded production remediation. Incidents are diagnosed and remediated by
humans only, by an unbounded agent (any action, fleet-wide), or by a bounded agent (runbook actions only, canary on
one cell first, automatic rollback). Synthetic; seeded; standard library only. Every rate is an assumption."""
import random

def run(seed=801, incidents=5000, cells=20, p_diag=0.75, p_action_ok=0.9, p_harm_if_wrong=0.3, canary_detect=0.9,
        human_mttr=(30, 60), agent_mttr=(3, 8), p_in_runbook=0.7):
    out = {}
    for mode in ("human only", "unbounded agent", "bounded agent"):
        rng = random.Random(seed); ttr = []; harmful = 0; harm_cell_min = 0.0; escalated = 0
        for _ in range(incidents):
            if mode == "human only": ttr.append(rng.uniform(*human_mttr)); continue
            if mode == "bounded agent" and rng.random() > p_in_runbook:
                escalated += 1; ttr.append(rng.uniform(*human_mttr)); continue
            right = rng.random() < p_diag and rng.random() < p_action_ok
            if right: ttr.append(rng.uniform(*agent_mttr)); continue
            harms = rng.random() < p_harm_if_wrong
            if not harms: ttr.append(rng.uniform(*agent_mttr) + rng.uniform(*human_mttr)); continue   # no effect; human takes over
            harmful += 1
            if mode == "unbounded agent":
                harm_cell_min += cells * rng.uniform(10, 40); ttr.append(rng.uniform(*human_mttr) + 20)
            else:
                if rng.random() < canary_detect: harm_cell_min += 1 * rng.uniform(2, 5); ttr.append(rng.uniform(*agent_mttr) + rng.uniform(*human_mttr))
                else: harm_cell_min += cells * rng.uniform(10, 40); ttr.append(rng.uniform(*human_mttr) + 20)
        s = sorted(ttr)
        out[mode] = {"mean_time_to_restore_min": round(sum(s) / len(s), 1), "p90_min": round(s[int(0.9 * len(s))], 1),
                     "incidents_made_worse": harmful, "harm_cell_minutes": round(harm_cell_min), "escalated_outside_runbook": escalated}
    return out

def experiment():
    return {"remediation": run()}
