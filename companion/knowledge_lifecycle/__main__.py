"""``python3 -m knowledge_lifecycle run --report PATH``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from knowledge_lifecycle.lifecycle import SOURCES, run_cases


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="knowledge_lifecycle")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    cases = run_cases()
    body = {
        "package": "knowledge_lifecycle",
        "passed": sum(1 for case in cases if case["passed"]),
        "total": len(cases),
        "tests": cases,
        "source_sha256": {item["id"]: hashlib.sha256(item["text"].encode()).hexdigest() for item in SOURCES},
        "python": platform.python_version(),
        "vectors": "hash-bucket-exact-scan",
        "boundaries": ["not_ocr", "not_ann_relevance", "not_physical_erasure"],
    }
    Path(args.report).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{body['passed']} of {body['total']} passed -> {args.report}")
    return 0 if body["passed"] == body["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
