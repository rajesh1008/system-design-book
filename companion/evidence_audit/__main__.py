"""``python3 -m evidence_audit --output PATH``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import unittest
from pathlib import Path

from evidence_audit.audit import DOCUMENTS, QUESTIONS, investigate


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="evidence_audit")
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    result = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromName("evidence_audit.test_lab")
    )
    body = {
        "package": "evidence_audit",
        "passed": result.testsRun - len(result.failures) - len(result.errors),
        "tests": result.testsRun,
        "documents": len(DOCUMENTS),
        "questions": {name: question["outcome"] for name, question in QUESTIONS.items()},
        "investigation": investigate(),
        "fixture_sha256": hashlib.sha256(json.dumps(DOCUMENTS, sort_keys=True).encode()).hexdigest(),
        "python": platform.python_version(),
        "live_web_searches": 0,
    }
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{body['passed']} of {body['tests']} passed -> {path}")
    return 0 if body["passed"] == body["tests"] else 1


if __name__ == "__main__":
    sys.exit(main())
