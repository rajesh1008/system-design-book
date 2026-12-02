# designlab_definitive

Supplementary laboratories for *The System Design for Agentic AI Handbook*, Definitive Mastery edition. This tree is a sibling of [`designlab/`](../designlab/). The packages there follow the longer companion's chapter numbers. The chapters in the table below are the Definitive Mastery numbering.

Run every command from this directory. Python 3.11 or later. The packages import one another as top-level modules (`planning` imports `foundations`, and so on), so this directory has to be on `PYTHONPATH`.

| Folder | Chapter | What it holds |
|---|---|---|
| [`foundations/`](foundations/) | 5 | Isolation anomalies, quorum staleness, fencing tokens, logical clocks, and DAG scheduling |
| [`planning/`](planning/) | 11 | Planners for the Lakeshore rebooking lab: search, HTN, CSP, MDP, MCTS, validation, and reasoning budgets |
| [`verification/`](verification/) | 24 | The Lakeshore refund checker: an explicit-state model, contracts, property tests, monitors, and TLA+ specs |
| [`learning/`](learning/) | 13 | Failure clustering, skill mining, off-policy evaluation, the winner's curse in prompt selection, forgetting and replay, and a promotion gate |
| [`multiagent/`](multiagent/) | 18 | Actors against shared state, contract-net allocation, signed-card version negotiation, correlated voting, herding, and team attribution |
| [`integration/`](integration/) | 20 | Schema compatibility and data contracts, outbox and inbox, change data capture, ERP and mainframe adapters, token exchange, process mining, registry, shadow migration, and change management |
| [`transactions/`](transactions/) | 6 | Exhaustive two-phase commit check, event sourcing with optimistic concurrency, CQRS read-model staleness, snapshots and upcasting |
| [`interaction/`](interaction/) | 16 | Reviewer staffing with Erlang C, progressive delegation, an automation-bias review model with stated parameters, and ETA quantiles |
| [`realtime/`](realtime/) | 16 | Voice activity detection and endpointing, voice latency budgets, accessibility-tree grounding, edge memory arithmetic, sensor hysteresis, and a safety shield |
| [`assurance/`](assurance/) | 23 | Component versus system evaluation with harness ablations, structural tool-call scoring, differential and metamorphic tests, sequential and Bayesian tests, rare events, and Pareto selection |
| [`casestudies/`](casestudies/) | 28, 29, 30 | All twenty case studies: coding-agent attempt budgets, research coverage and citation checking, voice latency and endpointing, browser verification and injection, CRM handoff and commitments, bounded SRE remediation, straight-through document decisions, SDLC gates and review staffing, governed fabric dependents and fan-out, permission-aware retrieval and freshness, multi-region failover effects, maker-checker reconciliation, memory deletion and context selection, admission control at scale, SOC triage and injection, credit fairness and adverse-action letters, sovereign cost and supply chain, false discovery control, escrow and reputation, gated self-improvement |
| [`capstone/`](capstone/) | 30 | Capstone steps 5, 6, 7, 8, 9, 12, 14, 17, 18, 19 and 20: validator-gated planning in the loop, supervisor orchestration with a saga, the model gateway, the signed agent registry, a live bubblewrap sandbox, tenant budgets and fair queueing, leases with idempotency and fencing, the approval service, generated Kubernetes manifests applied to a live control plane, three-process regional failover, and the improvement pipeline |
| [`gaps/`](gaps/) | 7, 14, 15, 17, 20, 21, 22, 26, 27 | Tail latency, hedging and knapsack allocation; GraphRAG against iterative retrieval with entity resolution and shape checks; context budgets and memory consolidation; recorded-output replay and provider migration; process conformance and automation breakage; capabilities, least privilege, zero-trust reachability, memory poisoning, token exposure and FinOps guards; offline policy TTL and CRDT merge |
| [`deploy/`](deploy/) | 26 | Admission checks on Kubernetes manifests, canary and SPRT arithmetic, multi-region arithmetic, and illustrative Terraform |

## Tests

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v foundations.test_foundations
python3 -m unittest -v planning.test_planning
python3 -m unittest -v verification.test_verification
python3 -m unittest -v deploy.test_deploy
python3 -m unittest -v integration.test_integration
python3 -m unittest -v transactions.test_transactions
python3 -m unittest -v interaction.test_interaction
python3 -m unittest -v realtime.test_realtime
python3 -m unittest -v learning.test_learning
python3 -m unittest -v multiagent.test_multiagent
python3 -m unittest -v assurance.test_assurance
python3 -m unittest -v casestudies.test_casestudies casestudies.test_casestudies2 casestudies.test_casestudies3 casestudies.test_casestudies4 casestudies.test_casestudies5 casestudies.test_casestudies6 casestudies.test_casestudies7
python3 -m unittest -v capstone.test_capstone capstone.test_capstone2
python3 -m unittest -v gaps.test_gaps
```

One process can load all four modules:

```bash
export PYTHONPATH="$PWD"
python3 -m unittest -v foundations.test_foundations planning.test_planning \
    verification.test_verification deploy.test_deploy
```

The rebooking experiment uses deterministic mocks only. It makes no network calls and calls no model API:

```bash
python3 -m planning.experiment
```

Admission checks load the Kubernetes manifests with PyYAML. Install it when it is missing (`pip install pyyaml`). The other unit tests use the standard library.

### Labelled skips

Optional tools are gated with `unittest.skipUnless`. A missing tool is reported as a skip, with the reason string below. The Python checks in the same modules still run.

| Tests | Skip reason | When they run |
|---|---|---|
| `verification.test_verification.TLC` (three tests) | `TLC not available` | `java` is installed and `tla2tools.jar` is present. Point `TLA2TOOLS` at the jar when it lives somewhere other than the path the tests try by default. |
| `deploy.test_deploy.Schema` | `kubeconform not available` | `kubeconform` is at `$CH26_TOOLS/kubeconform`. `CH26_TOOLS` selects the tools directory. |
| `deploy.test_deploy.Terraform` | `terraform not initialised` | `terraform` is at `$CH26_TOOLS/terraform` and `deploy/terraform/.terraform/` exists after `terraform init`. |

`deploy/terraform/` is a teaching module for a hypothetical queue. It is validated with Terraform's mock provider when those tests run. It is not configured for a real project, and this tree contains no cloud credentials.

Recorded TLC text logs in `verification/tla/out/` are the small traces from the edition's model-check run, kept with the specs so a reader can compare them with a later TLC run.

## How this tree is tested in the repository

This repository has no continuous-integration workflow. [`designlab/run_all.sh`](../designlab/run_all.sh) runs the earlier companion from [`designlab/`](../designlab/) and leaves this tree alone, because these packages share short import names and are meant to be run with `PYTHONPATH` set to this directory. Use the commands above.
