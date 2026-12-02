"""``python3 -m load_scheduler --report PATH``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import sys
import time
from pathlib import Path

from load_scheduler.sim import CONFIGS, bootstrap_mean, run_config, worked_example


def build_report() -> dict:
    started = time.perf_counter()
    example = worked_example()
    campaigns = []
    for config in CONFIGS:
        rows = run_config(config)
        p95s = [row["interactive_p95"] for row in rows if row["interactive_p95"] is not None]
        p99s = [row["interactive_p99"] for row in rows if row["interactive_p99"] is not None]
        rng = random.Random(20261202 + config.seed_start)
        p95_mean, p95_low, p95_high = bootstrap_mean(p95s, rng)
        p99_mean, p99_low, p99_high = bootstrap_mean(p99s, random.Random(20261202 + config.seed_start))
        campaigns.append({
            "name": config.name,
            "kind": config.kind,
            "policy": config.policy,
            "reserve": config.reserve,
            "pending_credits": config.pending_credits,
            "cache": config.cache,
            "stalls": config.stalls,
            "seeds": [config.seed_start + i for i in range(config.seeds)],
            "offered": sum(row["offered"] for row in rows),
            "completed": sum(row["completed"] for row in rows),
            "rejected": sum(row["rejected"] for row in rows),
            "timed_out": sum(row["timed_out"] for row in rows),
            "canceled": sum(row["canceled"] for row in rows),
            "queued": sum(row["queued"] for row in rows),
            "in_flight": sum(row["in_flight"] for row in rows),
            "interactive_p95_mean": p95_mean,
            "interactive_p95_interval": [p95_low, p95_high],
            "interactive_p99_mean": p99_mean,
            "interactive_p99_interval": [p99_low, p99_high],
            "runs": [
                {key: row[key] for key in row if key != "interactive_latencies"}
                | {"interactive_latencies": row["interactive_latencies"]}
                for row in rows
            ],
        })
    source = Path(__file__).with_name("sim.py").read_bytes()
    return {
        "package": "load_scheduler",
        "worked_example": example,
        "configurations": len(campaigns),
        "simulations": sum(len(item["seeds"]) for item in campaigns),
        "campaigns": campaigns,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "model_calls": 0,
        "host_seconds": time.perf_counter() - started,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="load_scheduler")
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    report = build_report()
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"simulations={report['simulations']} host_seconds={report['host_seconds']:.2f} -> {path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
