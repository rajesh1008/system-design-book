# learning (Chapter 13, sections 13.3 to 13.11)

Chapter 13 lab, continual learning from operations: trajectories, failure clustering, skill discovery,
off-policy evaluation, selection bias in prompt optimization, forgetting and replay, and a promotion gate.
All data are synthetic and generated with fixed seeds.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v learning.test_learning
python3 -m learning.experiment
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
