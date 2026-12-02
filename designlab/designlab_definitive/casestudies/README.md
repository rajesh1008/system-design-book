# casestudies (Chapter 29, sections 29.2 to 29.7)

Chapter 29 lab for case study 9 (distributed scientific research agents) and case study 12 (a federated
marketplace for agents): false discoveries under naive, Bonferroni and Benjamini-Hochberg selection,
content-addressed provenance and invalidation, an exhaustive check of the escrow state machine, a Sybil
test of reputation, and the volume and cost estimates from the stated assumptions. Synthetic, seeded,
standard library only.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v casestudies.test_casestudies
python3 -m casestudies.experiment
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
