"""``python3 -m effect_recovery demo|verify``."""

from __future__ import annotations

import argparse
import json
import platform
import sys

from effect_recovery.scenarios import run_all


def demo(path: str) -> dict:
    body = {
        "package": "effect_recovery",
        "stores": ["sqlite_control", "sqlite_supplier"],
        "states": [
            "reserved", "attempting", "committed", "failed", "unknown",
            "escalated", "abandoned", "compensating", "compensated",
        ],
        "forbidden": ["unknown->failed", "committed->attempting"],
        "example": {
            "name": "absent_now_committed_later",
            "lookup_at_45s": "not_found",
            "commit_at_50s": "applied",
            "resend": "refused",
        },
        "python": platform.python_version(),
        "model_calls": 0,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(body, handle, indent=2)
        handle.write("\n")
    return body


def verify(path: str) -> dict:
    results = run_all()
    failed = [item["name"] for item in results if not item["passed"]]
    body = {
        "package": "effect_recovery",
        "passed": len(results) - len(failed),
        "failed": failed,
        "tests": results,
        "python": platform.python_version(),
        "model_calls": 0,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(body, handle, indent=2)
        handle.write("\n")
    return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="effect_recovery")
    sub = parser.add_subparsers(dest="command", required=True)
    demo_parser = sub.add_parser("demo")
    demo_parser.add_argument("--output", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if args.command == "demo":
        demo(args.output)
        print(f"wrote {args.output}")
        return 0
    body = verify(args.output)
    print(f"{body['passed']} passed, {len(body['failed'])} failed -> {args.output}")
    return 0 if not body["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
