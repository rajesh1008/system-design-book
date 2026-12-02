"""``python3 -m planner_comparison verify|run``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import unittest
from pathlib import Path

from planner_comparison.engine import (
    PLANNERS,
    distinct,
    instances,
    run_planner,
    stock_trap_assignment,
    summarize,
)


def _time(name, rows):
    start = time.perf_counter()
    results = run_planner(name, rows)
    elapsed = time.perf_counter() - start
    return results, elapsed


def comparison(seed: int, variants: int, credits: int) -> dict:
    rows = instances(seed, variants)
    planners = {}
    timings = {}
    for name in PLANNERS:
        start = time.perf_counter()
        results = run_planner(name, rows)
        timings[name] = (time.perf_counter() - start) * 1000
        summary = summarize(rows, results)
        summary["host_planning_ms"] = timings[name]
        planners[name] = summary
    widths = {}
    static_rows = [row for row in rows if row["family"] not in {"repair_stock", "repair_timeout", "repair_handoff"}]
    for width in (1, 2, 3):
        results = run_planner("P4", static_rows, width=width)
        widths[str(width)] = sum(1 for item in results if item["outcome"] == "complete")
    source = Path(__file__).with_name("engine.py").read_bytes()
    return {
        "package": "planner_comparison",
        "seed": seed,
        "variants": variants,
        "credits": credits,
        "cases_per_planner": len(rows),
        "distinct_instances": len(distinct(rows)),
        "planners": planners,
        "beam_widths_on_static": widths,
        "stock_trap": {key: value is not None for key, value in stock_trap_assignment(2).items()},
        "model_calls": 0,
        "model_tokens": 0,
        "assumed_read_ms": 20,
        "assumed_dispatch_ms": 80,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "note": "Host planning milliseconds are this machine's measurement. The book's 0.179/0.139/0.197/0.159 ms figures are from CPython 3.12.16 and are not reused.",
    }


def verify(path: str) -> dict:
    suite = unittest.defaultTestLoader.loadTestsFromName("planner_comparison.test_lab")
    result = unittest.TextTestRunner(stream=open(path + ".log", "w"), verbosity=0).run(suite) if False else None
    # Run the suite in-process and record names.
    loader = unittest.defaultTestLoader.loadTestsFromName("planner_comparison.test_lab")
    buffer = unittest.TestResult()
    loader.run(buffer)
    body = {
        "passed": buffer.testsRun - len(buffer.failures) - len(buffer.errors),
        "failed": len(buffer.failures) + len(buffer.errors),
        "tests": buffer.testsRun,
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="planner_comparison")
    sub = parser.add_subparsers(dest="command", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--report", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--seed", type=int, required=True)
    run_parser.add_argument("--variants", type=int, required=True)
    run_parser.add_argument("--credits", type=int, required=True)
    run_parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    if args.command == "verify":
        body = verify(args.report)
        print(f"{body['passed']} of {body['tests']} passed -> {args.report}")
        return 0 if body["failed"] == 0 else 1
    body = comparison(args.seed, args.variants, args.credits)
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"cases={body['cases_per_planner']} distinct={body['distinct_instances']} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
