# capstone (Chapter 30, sections 30.2 to 30.12)

Capstone steps 5, 7, 14, 18, 19 and 20, built on the other packages in this tree:

| Module | Step | What it does |
|---|---|---|
| `plan_loop.py` | 5 | Wires the Chapter 11 validator and A* planner into the agent loop: validate, repair, replan on surprises, with a replanning budget |
| `distributed.py` | 7 | Lease-based task execution with crashes and paused workers; idempotency keys and fencing tokens; scaling and hedged requests |
| `approvals.py` | 14 | Approval and escalation service: evidence packets, self-approval block, four eyes, SLA escalation, deny by default, hash-chained audit, the approval card |
| `k8sgen.py` | 18 | Kubernetes manifests generated from the service catalog; admission rules, reachability equals call graph, rollout order, drain capacity, mutants |
| `failover.py` | 19 | Two-region failover of the workflow store with a partitioned primary: RPO, RTO, duplicate refunds, epoch fencing |
| `improve.py` | 20 | Controlled improvement: failure clusters, offline and held-out evaluation, promotion gate, SPRT canary, rollback |

All rates, durations and error rates are stated assumptions in the module docstrings. The manifests have not been applied to a cluster.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v capstone.test_capstone
python3 -m capstone.experiment
python3 -c "from capstone.k8sgen import write; write('capstone/k8s/capstone.yaml')"
kubeconform -strict -summary -ignore-missing-schemas capstone/k8s/capstone.yaml    # optional
```

From the repository root the same check is:

```bash
kubeconform -strict -summary -ignore-missing-schemas designlab/designlab_definitive/capstone/k8s/capstone.yaml
```

Install [kubeconform](https://github.com/yannh/kubeconform) first (the release binary, or `go install github.com/yannh/kubeconform/cmd/kubeconform@latest`). `-ignore-missing-schemas` skips a kind when kubeconform has no OpenAPI schema for it. The unit tests do not call kubeconform.

Output is deterministic (identical under different `PYTHONHASHSEED` values). `k8sgen` needs PyYAML.
