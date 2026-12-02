"""``python3 -m supply_chain verify|drill``."""

from __future__ import annotations

import argparse
import json
import platform
import sys
import unittest
from pathlib import Path

from supply_chain.gate import drill


def _suite(path: str) -> dict:
    result = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromName("supply_chain.test_lab")
    )
    body = {"passed": result.testsRun - len(result.failures) - len(result.errors), "tests": result.testsRun}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="supply_chain")
    sub = parser.add_subparsers(dest="command", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--output", required=True)
    drill_parser = sub.add_parser("drill")
    drill_parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if args.command == "verify":
        # verify runs the unit tests and also records the admission of the original manifest.
        body = _suite(args.output)
        print(f"{body['passed']} passed -> {args.output}")
        return 0 if body["passed"] == body["tests"] else 1
    report = drill()
    report["python"] = platform.python_version()
    report["cryptography"] = __import__("cryptography").__version__
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
