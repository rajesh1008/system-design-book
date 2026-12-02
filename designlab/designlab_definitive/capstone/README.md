# capstone (Chapter 30, sections 30.2 to 30.12 and 30.18 to 30.28)

Capstone steps 5, 6, 7, 8, 9, 12, 14, 17, 18, 19 and 20, built on the other packages in this tree:

| Module | Step | What it does |
|---|---|---|
| `plan_loop.py` | 5 | Wires the Chapter 11 validator and A* planner into the agent loop: validate, repair, replan on surprises, with a replanning budget |
| `distributed.py` | 7 | Lease-based task execution with crashes and paused workers; idempotency keys and fencing tokens; scaling and hedged requests |
| `approvals.py` | 14 | Approval and escalation service: evidence packets, self-approval block, four eyes, SLA escalation, deny by default, hash-chained audit, the approval card |
| `k8sgen.py` | 18 | Kubernetes manifests generated from the service catalog; admission rules, reachability equals call graph, rollout order, drain capacity, mutants |
| `failover.py` | 19 | Two-region failover of the workflow store with a partitioned primary: RPO, RTO, duplicate refunds, epoch fencing |
| `orchestrate.py` | 6 | Supervisor with a DAG, typed handoff contracts, a verifier on a different model and a saga; against a single agent and peer handoffs |
| `modelgw.py` | 8 | Model gateway: router, circuit breaker, retry budget, deadlines, fallback; one hour with an outage and a brownout, in virtual time |
| `registry.py` | 9 | Agent registry: Ed25519-signed cards (needs `cryptography`; tests skip without it), caret versions, revocation, sunset, heartbeat TTL, constraint search, index checked against a scan |
| `sandbox_live.py` | 12 | Live: untrusted Python and headless Chrome inside bubblewrap with rlimits, attacked eleven ways, against a plain subprocess (needs `bwrap`; Chrome optional) |
| `tenancy.py` | 17 | Budget race with real threads (check-then-charge, reservation, hierarchical), noisy neighbour FIFO vs DRR, tenant-scoped cache keys |
| `k8slive.py` | 18 | Live: applies the generated manifests to a real control plane and tests admission, Pod Security, RBAC, spread, PDB eviction, rollout, node loss. Start one with `k8s/live/up.sh WORKDIR` (etcd, kube-apiserver, controller-manager, scheduler; nodes simulated by KWOK; no containers) |
| `regions_live.py` | 19 | Live: three regions as three processes with SQLite and HTTP; leases, epochs, elections; a partitioned primary under three designs |
| `improve.py` | 20 | Controlled improvement: failure clusters, offline and held-out evaluation, promotion gate, SPRT canary, rollback |

All rates, durations and error rates are stated assumptions in the module docstrings. The manifests have been applied to a real control plane with KWOK-simulated nodes (`k8slive.py`); no containers ran and NetworkPolicies were not enforced (no CNI).

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v capstone.test_capstone
python3 -m capstone.experiment
python3 -m unittest -v capstone.test_capstone2
python3 -m capstone.experiment2        # steps 6, 8, 9, 17
python3 -m capstone.sandbox_live       # step 12, needs bwrap
python3 -m capstone.regions_live       # step 19, about 45 s
capstone/k8s/live/up.sh /tmp/k8s && export KUBECONFIG=/tmp/k8s/run/kc KUBECTL=/tmp/k8s/bin/kubectl
python3 -m capstone.k8slive            # step 18
capstone/k8s/live/down.sh /tmp/k8s
python3 -c "from capstone.k8sgen import write; write('capstone/k8s/capstone.yaml')"
kubeconform -strict -summary -ignore-missing-schemas capstone/k8s/capstone.yaml    # optional
```

From the repository root the same check is:

```bash
kubeconform -strict -summary -ignore-missing-schemas designlab/designlab_definitive/capstone/k8s/capstone.yaml
```

Install [kubeconform](https://github.com/yannh/kubeconform) first (the release binary, or `go install github.com/yannh/kubeconform/cmd/kubeconform@latest`). `-ignore-missing-schemas` skips a kind when kubeconform has no OpenAPI schema for it. The unit tests do not call kubeconform.

Output of `experiment` and `experiment2` is deterministic (identical under different `PYTHONHASHSEED` values), except the step 17 budget race (real threads) and the step 9 lookup timings. The live steps report timings that vary by run. `k8sgen` needs PyYAML.
