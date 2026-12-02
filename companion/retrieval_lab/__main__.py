"""``python3 -m retrieval_lab run --ocr captured --output DIR``."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path

from retrieval_lab.ann import evaluate
from retrieval_lab.corpus import captured_words, source_hashes, structural_blocks
from retrieval_lab.search import ablation


BOOK = {
    "windows_no_dedup_before": {"tasks": "10/12", "groups": "11/14"},
    "windows_dedup_before": {"tasks": "10/12", "groups": "12/14"},
    "structural_no_dedup_before": {"tasks": "11/12", "groups": "13/14"},
    "structural_dedup_before": {"tasks": "12/12", "groups": "14/14"},
    "structural_dedup_after": {"tasks": "10/12", "groups": "12/14"},
}


def _pair(summary):
    return {"tasks": f"{summary['tasks']}/{summary['task_total']}", "groups": f"{summary['groups']}/{summary['group_total']}"}


def build(ocr: str) -> dict:
    blocks = structural_blocks()
    words = captured_words()
    if ocr == "live":
        if shutil.which("tesseract") is None:
            ocr_result = {"mode": "live", "available": False, "words": None}
        else:
            ocr_result = {"mode": "live", "available": True, "note": "live OCR is a separate claim from the captured fixture"}
    else:
        ocr_result = {"mode": "captured", "available": True, "words": len(words), "engine": "retained Tesseract TSV, not executed here"}
    measured = {
        "windows_no_dedup_before": _pair(ablation("windows", False, "before")),
        "windows_dedup_before": _pair(ablation("windows", True, "before")),
        "structural_no_dedup_before": _pair(ablation("structural", False, "before")),
        "structural_dedup_before": _pair(ablation("structural", True, "before")),
        "structural_dedup_after": _pair(ablation("structural", True, "after")),
    }
    return {
        "package": "retrieval_lab",
        "sources": 17,
        "blocks": len(blocks),
        "ocr": ocr_result,
        "source_sha256": source_hashes(),
        "ablation": measured,
        "book_ablation": BOOK,
        "ann": evaluate(),
        "python": platform.python_version(),
        "model_calls": 0,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="retrieval_lab")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--ocr", choices=("captured", "live"), required=True)
    run.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    body = build(args.ocr)
    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "run_report.json").write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"blocks={body['blocks']} ocr={body['ocr']['mode']} -> {destination / 'run_report.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
