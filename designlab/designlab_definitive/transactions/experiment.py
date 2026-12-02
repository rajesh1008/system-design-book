"""Chapter 6 gap-fill experiments. Run: python3 -m transactions.experiment (from companion/designlab_definitive)"""
import json
from . import twopc, eventsourcing as es

if __name__ == "__main__":
    res = {"2pc_exhaustive_n3": twopc.enumerate_all(3), "2pc_exhaustive_n5": twopc.enumerate_all(5),
           "commit_probability": {f"p{p}_n{n}": round(twopc.commit_probability(p, n), 4) for p in (0.999, 0.99) for n in (2, 3, 5)},
           "blocked_lock_seconds_3x120": twopc.blocked_lock_seconds(3, 120),
           "race_read_model_one_agent": es.race(check="read_model", agents=1), "race_read_model": es.race(check="read_model"), "race_write_side": es.race(check="write_side"),
           "snapshot": es.snapshot_check()}
    print(json.dumps(res, indent=1))
