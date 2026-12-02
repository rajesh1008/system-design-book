"""Run: python3 -m realtime.experiment (from companion/designlab_definitive)"""
import json
from . import vad, latency, a11y, edge, physical
if __name__ == "__main__":
    print(json.dumps({
        "vad_frame_accuracy": vad.frame_accuracy(), "endpoint_sweep": vad.endpoint_sweep(),
        "latency_cascade": latency.simulate(latency.CASCADE), "latency_s2s": latency.simulate(latency.S2S),
        "cascade_p95_tail_shares": latency.p95_share(latency.CASCADE),
        "a11y_grounding": a11y.trial(),
        "edge_6gb_8k": [dict(zip(("shape", "bits", "weights_gb", "kv_gb", "total_gb", "fits"), r)) for r in edge.table()],
        "shield_off": physical.drive(use_shield=False), "shield_on": physical.drive(), "hysteresis": physical.hysteresis_demo(),
    }, indent=1))
