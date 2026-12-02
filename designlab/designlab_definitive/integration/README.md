# integration (Chapter 20)

Laboratory for Chapter 20, *Enterprise Integration and Reusable Agent Fabrics*, of *The System Design for Agentic AI Handbook*, Definitive Mastery edition, by Rajesh Ranjan Mahapatra.

**All workloads, systems and rates are hypothetical teaching values.** No vendor product is exercised. Standard library only (Python 3.11 or later).

| Module | Section | What it shows |
|---|---|---|
| `contracts.py` | 20.7, 20.9 | Schema compatibility modes (backward, forward, full, transitive), CloudEvents 1.0 envelope check, data contracts with semantic, distribution and freshness rules |
| `outbox.py` | 20.7 | Dual write (commit first, publish first) against transactional outbox, with and without an idempotent inbox, under injected crashes |
| `cdc.py` | 20.8 | Log-based change data capture with resume from a committed position, against polling an `updated_at` column |
| `adapters.py` | 20.4, 20.10 | Ports and adapters: balanced ERP journal, mainframe record with COBOL COMP-3 packed decimal and EBCDIC, anti-corruption layer for reservation status codes |
| `identity.py` | 20.6 | Token-exchange broker (RFC 8693 style), safe against naive, checked exhaustively over 32,768 cases; deprovisioning exposure |
| `process_mining.py` | 20.12 | Synthetic event log, variants, directly-follows graph, fitness against a reference model, automation-candidate scoring |
| `registry.py` | 20.13 | Agent registry entries checked for evidence age, capability versions, data classes and autonomy |
| `migration.py` | 20.14 | Shadow mode against a rules engine, Wilson intervals, promotion gate and sample sizes (the candidate is simulated, not a model) |
| `itsm.py` | 20.15 | Standard, normal and emergency changes for agent-proposed changes |

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v integration.test_integration
python3 -m integration.experiment
```

The experiment prints JSON. Its output is deterministic: it was identical under `PYTHONHASHSEED=1` and `PYTHONHASHSEED=2` in the recorded run of 2 December 2026, in which all 13 tests passed.
