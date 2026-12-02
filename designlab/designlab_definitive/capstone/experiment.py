"""Runs every capstone step and prints the numbers quoted in Chapter 30 (sections 30.2 to 30.12)."""
import json
from . import plan_loop, distributed, approvals, k8sgen, failover, improve

def main():
    out = {"step05_plan_loop": plan_loop.compare(),
           "step07_distributed": {m: distributed.simulate(mode=m) for m in ("none", "idempotent", "fenced")},
           "step07_scaling_makespan_s": distributed.scaling(),
           "step07_hedging": distributed.hedging(),
           "step14_staffing": approvals.staffing(),
           "step14_invariants": approvals.invariants(),
           "step18_manifests": k8sgen.report(),
           "step19_failover": failover.run(),
           "step20_escalation_clusters": improve.escalation_clusters(),
           "step20_pipeline": improve.pipeline()}
    print(json.dumps(out, indent=1, default=str))

if __name__ == "__main__":
    main()
