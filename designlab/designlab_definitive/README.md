# designlab_definitive

Supplementary laboratories for *The System Design for Agentic AI Handbook*, Definitive Mastery edition. This tree is a sibling of [`designlab/`](../designlab/). The packages there follow the longer companion's chapter numbers. The chapters in the table below are the Definitive Mastery numbering.

Run every command from this directory. Python 3.11 or later. The four packages import one another as top-level modules (`planning` imports `foundations`, and so on), so this directory has to be on `PYTHONPATH`.

| Folder | Chapter | What it holds |
|---|---|---|
| [`foundations/`](foundations/) | 5 | Isolation anomalies, quorum staleness, fencing tokens, logical clocks, and DAG scheduling |
| [`planning/`](planning/) | 11 | Planners for the Lakeshore rebooking lab: search, HTN, CSP, MDP, MCTS, validation, and reasoning budgets |
| [`verification/`](verification/) | 24 | The Lakeshore refund checker: an explicit-state model, contracts, property tests, monitors, and TLA+ specs |
| [`deploy/`](deploy/) | 26 | Admission checks on Kubernetes manifests, canary and SPRT arithmetic, multi-region arithmetic, and illustrative Terraform |

## Tests

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v foundations.test_foundations
python3 -m unittest -v planning.test_planning
python3 -m unittest -v verification.test_verification
python3 -m unittest -v deploy.test_deploy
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
