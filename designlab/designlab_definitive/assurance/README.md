# assurance (Chapter 23, sections 23.3 to 23.12)

Chapter 23 lab, assurance beyond the golden set: component versus system evaluation in a stateful
simulator with harness ablations, structural tool-call scoring, differential and metamorphic testing,
peeking versus sequential tests, Bayesian comparison, rare-event estimation, and Pareto selection of
agent configurations. Synthetic, seeded, standard library only.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v assurance.test_assurance
python3 -m assurance.experiment
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
