# transactions (Chapter 6, sections 6.3 to 6.7)

Exhaustive two-phase commit check with presumed abort, commit probability and lock-time arithmetic, an event-sourced refund aggregate with optimistic concurrency, a lagging CQRS read model, snapshots and upcasting. Standard library only.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v transactions.test_transactions
python3 -m transactions.experiment
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
