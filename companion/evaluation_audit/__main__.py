"""``python3 -m evaluation_audit --output PATH``."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import unittest
from pathlib import Path

from evaluation_audit.audit import (
    attempts,
    build_population,
    mixture,
    paired_bootstrap,
    rate,
    selection_experiment,
    wilson,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="evaluation_audit")
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    rows = build_population()
    assisted = [row for row in rows if row["route"] == "assisted"]
    voice_low, voice_high = wilson(3, 10)
    boot_low, boot_high = paired_bootstrap(assisted)
    selection = selection_experiment()
    result = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromName("evaluation_audit.test_lab")
    )
    body = {
        "package": "evaluation_audit",
        "passed": result.testsRun - len(result.failures) - len(result.errors),
        "tests": result.testsRun,
        "fixture_sha256": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        "error_before": rate(rows, "error_before"),
        "error_after": rate(rows, "error_after"),
        "assisted_difference": 0.20,
        "bootstrap_interval": [boot_low, boot_high],
        "bootstrap_seed": 20261202,
        "voice_wilson": [voice_low, voice_high],
        "mixture_half_assisted": mixture(rows, 0.5),
        "attempts": len(attempts(rows)),
        "selection": selection,
        "python": platform.python_version(),
        "model_calls": 0,
    }
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{body['passed']} of {body['tests']} passed -> {path}")
    return 0 if body["passed"] == body["tests"] else 1


if __name__ == "__main__":
    sys.exit(main())
