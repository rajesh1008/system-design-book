# realtime (Chapter 16, sections 16.7 to 16.9)

Energy-based voice activity detection on synthetic audio and the silence-endpointing trade-off, Monte Carlo voice-turn latency budgets (cascaded against speech-to-speech, hypothetical component distributions), accessibility-tree grounding against coordinate replay, edge memory arithmetic (weights plus KV cache, hypothetical model shapes), sensor hysteresis, and a stopping-distance safety shield. Standard library only.

## Run

```bash
cd designlab/designlab_definitive
export PYTHONPATH="$PWD"
python3 -m unittest -v realtime.test_realtime
python3 -m realtime.experiment
```
