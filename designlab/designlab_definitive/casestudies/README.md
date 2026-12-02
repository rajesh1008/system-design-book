# casestudies (Chapters 28, 29 and 30)

Labs for seven case studies. Synthetic, seeded, standard library only. Every input marked as an assumption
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

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v casestudies.test_casestudies casestudies.test_casestudies2 casestudies.test_casestudies3 casestudies.test_casestudies4
python3 -m casestudies.experiment     # case studies 9 and 12
python3 -m casestudies.experiment2    # case studies 2 and 15
python3 -m casestudies.experiment3    # case studies 7, 10 and 13
python3 -m casestudies.experiment4    # case study 14
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
