# gaps (Chapters 7, 14, 15, 17, 20, 21, 22, 26 and 27)

Laboratories added in checkpoint D013 to close the coverage gaps of the Definitive Mastery edition. Every module is synthetic, seeded and standard-library only. Rates, prices and distributions are stated assumptions in each module's docstring; the numbers printed are measurements of these simulations, not of any production system.

| Module | Chapter sections | What it measures |
|---|---|---|
| `ops.py` | 7.3 to 7.8 | Fan-out tail amplification, sequential chains, hedged requests; model allocation as a multiple-choice knapsack against a heuristic |
| `knowledge.py` | 14.3 to 14.9 | Entity resolution (exact, normalized, fuzzy, blocking); multi-hop questions by flat, iterative and graph retrieval; a global question; shape validation of extracted triples |
| `context.py` | 15.4 to 15.9 | Truncation, extractive compression and structured state under context budgets; append-only against consolidated memory |
| `migration.py` | 17.4 to 17.10 | Live calls against recorded-output replay; per-category shadow evaluation of a provider migration; feature conformance |
| `integration.py` | 20.20 to 20.27 | Conformance checking of agent traces against a purchase-to-pay model; broken days for RPA, an agent on the interface and a versioned API |
| `security.py` | 21.3 to 21.10, 22.2, 27.3 | Confused deputy under ambient authority, on-behalf-of checks and capabilities; least privilege from usage; zero-trust reachability; memory poisoning; token exposure; runaway-spend guards |
| `edge.py` | 26.19 to 26.23 | Offline policy-cache TTL against acting on revoked policy; last-writer-wins against a PN-counter merge |

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v gaps.test_gaps
python3 -m gaps.experiment            # all modules, JSON output
python3 -m gaps.experiment security   # one module
```

The recorded output is deterministic: it was identical under two `PYTHONHASHSEED` values.
