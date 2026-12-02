"""``python3 -m recovery_races --report PATH``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from recovery_races.races import SCENARIOS, cancel_then_apply, seven_run_inventory


def build_report() -> dict:
    results = []
    for name, fn in SCENARIOS.items():
        results.append({"name": name, "passed": bool(fn())})
    schedule = [
        {"t": event["t"], "event": event["event"], "phase": event["phase"]}
        for event in cancel_then_apply().events
    ]
    source = Path(__file__).resolve().parents[1] / "effect_recovery" / "supplier.py"
    return {
        "package": "recovery_races",
        "passed": sum(1 for item in results if item["passed"]),
        "tests": results,
        "schedule": schedule,
        "recovery_inventory": seven_run_inventory(),
        "supplier": "effect_recovery.supplier.Supplier",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "model_calls": 0,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="recovery_races")
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    body = build_report()
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{body['passed']} passed -> {path}")
    return 0 if body["passed"] == len(body["tests"]) else 1


if __name__ == "__main__":
    sys.exit(main())
