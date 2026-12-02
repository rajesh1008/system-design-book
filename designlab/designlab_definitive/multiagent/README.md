# multiagent (Chapter 18, sections 18.2 to 18.11)

Chapter 18 lab, multi-agent coordination: actors versus shared state, contract-net allocation and plan
conflicts, capability and version negotiation with signed cards, correlated voting, herding dynamics, and
team evaluation with ablation and Shapley values. Synthetic, seeded, standard library only.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v multiagent.test_multiagent
python3 -m multiagent.experiment
```

Output is deterministic (identical under different `PYTHONHASHSEED` values).
