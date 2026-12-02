# casestudies (Chapters 28, 29 and 30)

Labs for the case studies. Synthetic, seeded, standard library only. Every input marked as an assumption
in the code is an assumption, not a measurement.

| Module | Book sections | Case study | What it measures |
|---|---|---|---|
| `science.py` | 29.2 | 9, distributed scientific research agents | False discoveries under naive, Bonferroni and Benjamini-Hochberg selection; content-addressed provenance and invalidation; estimates |
| `marketplace.py` | 29.3 | 12, federated marketplace for agents | Exhaustive check of the escrow state machine; a Sybil test of reputation; estimates |
| `assistant.py` | 28.3 | 2, personal assistant with long-term memory | Deletion propagation and crypto-shredding across derived copies; budgeted context selection; estimates |
| `scale.py` | 28.4 | 15, platform serving one million users | GPU estimates with prefix caching; admission control and priority under a spike; autoscaling lag |
| `socagent.py` | 29.8 | 7, autonomous cybersecurity analyst | Tiered containment; close threshold against analyst staffing (Erlang C); injection through a text-parsed verdict |
| `underwriting.py` | 29.9 | 10, AI credit underwriting | A proxy feature under label bias; adverse impact ratio; reason codes; an adverse-action letter checker |
| `selfimprove.py` | 30.13 | 14, safely self-improving harness | Five promotion gates over 300 rounds: write scope, paired held-out margin, hidden safety suite; evaluation tampering, reward hacking and the winner's curse |
| `sovereign.py` | 29.10 | 13, sovereign self-hosted platform | Cost break-even and throughput sensitivity; N+k spares against repair time; model artifact verification levels |
| `fabric.py` | 29.15 | 1, enterprise-wide governed agent fabric | Propagation of a vulnerable capability version with and without a registry; cycle refusal and worst-case fan-out; estimates |
| `kip.py` | 29.16 | 11, enterprise knowledge intelligence platform | Permission filter placement (none, after top-k, inside retrieval); nightly against CDC freshness; estimates |
| `durable.py` | 29.17 | 16, multi-region durable execution engine | Re-executed steps and duplicate effects after regional failover under replication lag, with keys, fencing, reconciliation and lease wait |
| `recon.py` | 29.18 | 17, multi-agent finance and reconciliation | Rules, single agent, independent and correlated maker-checker; checker miss-rate sweep against a 1-in-100 requirement |
| `coding.py` | 28.9 | 3, coding agent (architectural analogue) | Wrong merges against attempt budget and test coverage; cost per developer |
| `research.py` | 28.10 | 4, deep research (architectural analogue) | Coverage against search budget; unsupported claims with and without a citation checker |
| `voice.py` | 28.11 | 5, real-time voice agent platform | Cascaded against streaming latency; silence and semantic endpointing; GPU concurrency |
| `browser.py` | 28.12 | 6, browser and computer-use agent | Task success with and without per-step verification; followed injections with task-bound authority |
| `crm.py` | 28.13 | 18, enterprise CRM agent | Containment against handoff threshold; over-cap commitments with a policy check |
| `sre.py` | 29.23 | 8, SRE agent with bounded remediation | Human, unbounded and bounded remediation: time to restore, incidents made worse, harm in cell-minutes |
| `docproc.py` | 29.24 | 19, document processing and decisions | Straight-through share against errors for confidence thresholds, with and without cross-field rules; review hours |
| `sdlc.py` | 29.25 | 20, agentic SDLC automation | Change failure rate by gate set; review queue utilization and wait (Erlang C) |

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v casestudies.test_casestudies casestudies.test_casestudies2 casestudies.test_casestudies3 casestudies.test_casestudies4 casestudies.test_casestudies5 casestudies.test_casestudies6 casestudies.test_casestudies7
python3 -m casestudies.experiment     # case studies 9 and 12
python3 -m casestudies.experiment2    # case studies 2 and 15
python3 -m casestudies.experiment3    # case studies 7, 10 and 13
python3 -m casestudies.experiment4    # case study 14
python3 -m casestudies.experiment5    # case studies 1, 11, 16 and 17
python3 -m casestudies.experiment6    # case studies 3, 4, 5, 6 and 18
python3 -m casestudies.experiment7    # case studies 8, 19 and 20
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
