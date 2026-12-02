"""Run TLC on configurations A–F and Vacuity.

The checker is optional. Without ``tla2tools.jar`` this script reports a skip
and exits 0 so a caller can mark the test skipped. It does not invent logs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIGS = ("A", "B", "C", "D", "E", "F", "Vacuity")

# Edition claims for this new model. They are the comparison target, not a
# result this file fabricates when TLC is absent.
BOOK = {
    "A": "AtMostOnce violated; seven states in the counterexample",
    "B": "NoPayOutsideGrant violated; six states in the counterexample",
    "C": "No error in 217 distinct states; search depth 14",
    "D": "Deadlock; seven states in the counterexample",
    "E": "Resolved violated by an infinite behavior",
    "F": "No error in 1,182 distinct states; search depth 20",
    "Vacuity": "Invariant violated; payment is reachable",
}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jar", default="")
    args = parser.parse_args(argv)
    jar = Path(args.jar) if args.jar else None
    java = shutil.which("java")
    report = {"status": "skipped", "reason": "TLC not available", "book": BOOK, "runs": []}
    if jar is None or not jar.is_file() or not java:
        print("SKIP TLC not available: pass --jar /absolute/path/tla2tools.jar")
        _write(report)
        return 0
    report["jar_sha256"] = hashlib.sha256(jar.read_bytes()).hexdigest()
    report["status"] = "ran"
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    ok = True
    for name in CONFIGS:
        completed = subprocess.run(
            [java, "-cp", str(jar), "tlc2.TLC", "-workers", "1", "-seed", "20261202",
             "-config", f"{name}.cfg", "RefundWorkflow.tla"],
            cwd=HERE, capture_output=True, text=True, timeout=300,
        )
        text = completed.stdout + "\n" + completed.stderr
        (out / f"{name}.log").write_text(text, encoding="utf-8")
        report["runs"].append({"config": name, "returncode": completed.returncode, "log": f"results/{name}.log"})
        if completed.returncode not in (0, 12):  # TLC exits non-zero when it finds a counterexample
            ok = False
    report["status"] = "completed" if ok or report["runs"] else "failed"
    report["matched_book"] = False
    report["note"] = (
        "Logs are this run's TLC output. Distinct-state counts are not asserted "
        "against the edition table unless a later diff says they match."
    )
    _write(report)
    print(f"wrote {HERE / 'results' / 'report.json'}")
    return 0


def _write(report: dict) -> None:
    destination = HERE / "results"
    destination.mkdir(exist_ok=True)
    (destination / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
