# companion

Supplementary laboratories for the Visual Edition of *System Design for Agentic AI*. Commands run from this directory with Python 3.11 or newer. The packages import as top-level modules (`python3 -m effect_recovery`, and so on).

These are deterministic local references. They do not call a model API or a cloud service. Optional tools are skipped, not treated as passes: TLC when `tla2tools.jar` is absent, and live Tesseract when the `tesseract` binary is absent. The captured OCR path reads the retained TSV in `retrieval_lab/ocr_capture.tsv`.

| Package | Chapter | What it holds |
|---|---|---|
| [`effect_recovery/`](effect_recovery/) | 5 | Effect ledger and supplier simulator. `python3 -m effect_recovery demo --output effect_demo.json` and `verify --output effect_tests.json` |
| [`load_scheduler/`](load_scheduler/) | 7 and 12 | Discrete-event load. `python3 -m unittest -v load_scheduler.test_lab` then `python3 -m load_scheduler --report load_scheduler/results/report.json` |
| [`recovery_races/`](recovery_races/) | 8 | Cancellation races. Imports `effect_recovery.supplier`. `python3 -m unittest -v recovery_races.test_lab` then `python3 -m recovery_races --report recovery_races/results/report.json` |
| [`retrieval_lab/`](retrieval_lab/) | 13 and 15 | Extraction, fusion, IVF-Flat. `python3 -m retrieval_lab run --ocr captured --output retrieval_lab/results/reproduction` |
| [`knowledge_lifecycle/`](knowledge_lifecycle/) | 15 | Release, withdrawal, generation pin. `python3 -m knowledge_lifecycle run --report lifecycle_report.json` |
| [`planner_comparison/`](planner_comparison/) | 16 | Four planners. `verify` then `run --seed 1611 --variants 20 --credits 256` |
| [`trust_deployment/`](trust_deployment/) | 17 | Six loopback subprocesses. `python3 -m trust_deployment verify --report trust_deployment/results/report.json` |
| [`supply_chain/`](supply_chain/) | 21 | Ed25519 release gate. Needs `cryptography==50.0.0`. `unittest`, `verify`, and `drill` |
| [`evaluation_audit/`](evaluation_audit/) | 22.16–22.17 | `python3 -m evaluation_audit --output evaluation_audit/results/report.json` |
| [`evidence_audit/`](evidence_audit/) | 22.18 | `python3 -m evidence_audit --output evidence_audit/results/report.json` |
| [`companion_guide/`](companion_guide/) | 23 and L.8 | `formal/RefundWorkflow.tla`, `formal/run_checks.py`, `check_stateful.py`, `provenance/source_units.json`, `capstone_manifest.template.json` |

The combined retrieval command is:

```bash
python3 -m unittest -v retrieval_lab.test_lab knowledge_lifecycle.test_lifecycle
```

Run every package test with pytest from this directory:

```bash
python3 -m pytest
```

`supply_chain` imports `cryptography`. `companion_guide.check_stateful` imports `hypothesis` from [`requirements.txt`](companion_guide/requirements.txt):

```bash
python3 -m venv .venv-formal
.venv-formal/bin/python -m pip install -r companion_guide/requirements.txt
.venv-formal/bin/python -m companion_guide.check_stateful
```

TLC, from this directory once the jar is on disk:

```bash
python3 companion_guide/formal/run_checks.py --jar /absolute/path/tla2tools.jar
```

Without the jar the script prints `SKIP TLC not available` and `companion_guide/test_tlc.py` is skipped. The capstone file stays `not_integrated_or_deployed`.

## Printed figures this checkout reproduces

The Chapter 7 worked example returns 100 open offers, 80 closed offers, open p95 1.5645 s and closed p95 0.01 s. The planner table is 140/260, 140/260, 180/300 and 160/280 verified and correct-terminal counts, with HTN static regret 282 and beam widths 100, 120 and 140. The evaluation medians, route rates, Wilson interval for 3/10, the 7.5 to 32.5 point bootstrap, the zero-harm bounds, and the selection means 87.82% and 80.11% come out of the authored fixtures. Exact IVF scan cost is 1,536 comparisons; probing all 24 lists costs 1,560 and recalls 1. The float32 payload is 98,304 bytes.

## Printed figures this checkout does not reproduce

The edition's simulator, k-means initialization and debit weights are not specified tightly enough to force the remaining totals. The commands still run. They report what this code measured.

| Result | Book | This checkout |
|---|---|---|
| Open FIFO offered, completed, timed out, canceled | 25,421 / 19,398 / 5,499 / 524 | 25,173 / 23,707 / 1,153 / 313 |
| Closed FIFO offered, completed, timed out, canceled | 19,188 / 18,941 / 131 / 116 | 21,001 / 20,165 / 667 / 169 |
| Open shortest completed, timed out, canceled | 21,963 / 3,128 / 330 | 24,379 / 617 / 177 |
| Aging bound completed, rejected, timed out, canceled | 20,031 / 0 / 4,937 / 453 | 24,092 / 169 / 687 / 225 |
| Aging, 12 credits completed, rejected, timed out, canceled | 21,110 / 2,654 / 1,431 / 226 | 23,272 / 1,535 / 245 / 121 |
| Aging, cache removed, completed | 12,211 | 23,229 |
| Aging, stalls removed, completed | 21,244 | 24,886 |
| Open FIFO mean p95 and interval | 2.195 [1.957, 2.409] | 1.877 [1.602, 2.125] |
| Closed FIFO mean p95 and interval | 0.188 [0.185, 0.192] | 0.535 [0.434, 0.660] |
| Shortest mean p95 and interval | 0.761 [0.683, 0.845] | 0.508 [0.464, 0.552] |
| Aging mean p95 and interval | 1.807 [1.464, 2.120] | 1.046 [0.886, 1.210] |
| Open FIFO mean p99 and interval | 2.829 [2.758, 2.893] | 2.591 [2.454, 2.712] |
| Closed FIFO mean p99 and interval | 0.404 [0.362, 0.465] | 2.411 [2.323, 2.493] |
| Shortest mean p99 and interval | 2.194 [2.104, 2.284] | 1.858 [1.717, 1.997] |
| Aging mean p99 and interval | 2.788 [2.719, 2.856] | 2.084 [1.932, 2.223] |
| Load-test host wall time | 7.53 s on CPython 3.12.16 | 23.92 s for `pytest load_scheduler` here |
| Retrieval windows, no dedup | 10/12 tasks, 11/14 groups | 7/12, 8/14 |
| Retrieval windows, dedup | 10/12, 12/14 | 7/12, 9/14 |
| Retrieval structural, no dedup | 11/12, 13/14 | 9/12, 11/14 |
| Retrieval structural, dedup, before limit | 12/12, 14/14 | 10/12, 12/14 |
| Unsafe no-filter inapplicable chunks | 13 | 6 |
| Tasks with fewer than 3 eligible chunks | 3 | 0 |
| IVF one list recall and comparisons | 0.9396 / 100.52 | 0.3479 / 89.35 |
| IVF four lists | 1.0000 / 320.75 | 0.6792 / 283.85 |
| IVF twelve lists | 1.0000 / 879.67 | 0.9646 / 803.65 |
| Post-filter eligible recall | 0.0833 | 0.1042 |
| Planner credits per case, P1–P4 | 11.60, 16.53, 15.87, 14.87 | 5.07, 7.27, 7.67, 7.33 |
| Planner planning p95 | 0.179, 0.139, 0.197, 0.159 ms | not the same measurement; host-specific |
| TLC C and F distinct states | 217 and 1,182 | not measured; `test_tlc` skipped without the jar |
| Hypothesis machines and rule steps | 156 and 8,358 | 157 and 8,569 on Hypothesis 6.170.27 |

The structural-dedup-after-limit retrieval row does match the book (10/12 tasks, 12/14 groups), as do the exact-scan and all-list IVF costs above.
