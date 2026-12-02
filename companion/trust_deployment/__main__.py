"""``python3 -m trust_deployment verify --report PATH``."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

from trust_deployment.harness import run_scenarios


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="trust_deployment")
    sub = parser.add_subparsers(dest="command", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    results = run_scenarios()
    body = {
        "package": "trust_deployment",
        "passed": sum(1 for item in results if item["passed"]),
        "tests": len(results),
        "results": results,
        "processes": 6,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "docker_executed": False,
        "model_calls": 0,
    }
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{body['passed']} of {body['tests']} passed -> {path}")
    return 0 if body["passed"] == body["tests"] else 1


if __name__ == "__main__":
    sys.exit(main())
