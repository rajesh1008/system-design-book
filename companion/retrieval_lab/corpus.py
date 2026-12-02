"""Seventeen synthetic sources and the tasks that grade them."""

from __future__ import annotations

import hashlib
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Filler keeps the exception beyond the first 24-word window.
_FILLER = " ".join(f"context{i}" for i in range(20))

HTML_RULE = (
    "change fee lowest fare excluded submission deadline\n"
    "Change fee heading\n"
    f"The change fee is forty pounds {_FILLER}\n"
    "Exception: the lowest fare is excluded when the ticket was issued before 1 May.\n"
)
HTML_OTHER = "Baggage heading\nOne cabin bag is included on every Saver fare.\n"
CSV_TABLE = (
    "fare,condition,amount\n"
    "Saver,before 1 May,40\n"
    "Flex,any date,0\n"
    "Lowest,excluded by footnote,0\n"
    "# footnote: the lowest fare is excluded\n"
)
CODE = (
    "def fare_change(amount, issued):\n"
    "    return amount <= 40 and issued < cutoff\n"
    "\n"
    "def baggage(pieces):\n"
    "    return pieces <= 1\n"
)
RECEIPT = ("change fee lowest fare excluded " * 2) + "Receipts are required for every claim before the desk will pay."
DEADLINE = ("submission deadline " * 4) + "The submission deadline is Friday for a receipt that was already requested."
WITHDRAWN = "cabin bag saver fare " * 8 + "This withdrawn guide must not be returned."
OTHER_TENANT = "cabin bag saver fare " * 8 + "Other tenant change fee is forty pounds and not for Alice."
EXPIRED = "eligible note about seats " * 8 + "Expired waiver from last March is no longer applicable."
FUTURE = "eligible note about seats " * 6 + "Future rule that starts next year is not yet applicable."

SOURCES = [
    {"id": "html-fee", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": HTML_RULE},
    {"id": "html-bag", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": HTML_OTHER},
    {"id": "csv-fees", "kind": "csv", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": CSV_TABLE},
    {"id": "code-fare", "kind": "code", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": CODE},
    {"id": "scan-fee", "kind": "scan", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": ""},
    {"id": "guide-a", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": RECEIPT},
    {"id": "guide-b", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": RECEIPT},
    {"id": "guide-c", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": RECEIPT},
    {"id": "guide-d", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": RECEIPT},
    {"id": "guide-manager", "kind": "html", "tenant": "lakeshore", "grant": "manager", "valid": (0, 100), "withdrawn": False, "text": RECEIPT},
    {"id": "deadline", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": DEADLINE},
    {"id": "withdrawn-guide", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": True, "text": WITHDRAWN},
    {"id": "other-tenant", "kind": "html", "tenant": "other", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": OTHER_TENANT},
    {"id": "expired-rule", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 10), "withdrawn": False, "text": EXPIRED},
    {"id": "future-rule", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (80, 120), "withdrawn": False, "text": FUTURE},
    {"id": "claim-extra", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False,
     "text": "Eligible note heading " + " ".join(["context"] * 21) + " stays with its condition only in the full rule."},
    {"id": "alone", "kind": "html", "tenant": "lakeshore", "grant": "alice", "valid": (0, 100), "withdrawn": False, "text": "Only one eligible sentence for this narrow question."},
]
assert len(SOURCES) == 17


def source_hashes() -> dict[str, str]:
    hashes = {}
    for source in SOURCES:
        payload = source["text"].encode()
        if source["kind"] == "scan":
            payload = (HERE / "ocr_capture.tsv").read_bytes()
        hashes[source["id"]] = hashlib.sha256(payload).hexdigest()
    return hashes


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", " ".join(text.split()))


def tokens(text: str) -> list[str]:
    return [tok for tok in nfc(text).casefold().replace("<=", " <= ").split() if tok]


def structural_blocks() -> list[dict]:
    blocks = []

    def add(source_id, text, location):
        blocks.append({"source": source_id, "text": text, "location": location, "faithful": nfc(text)})

    for source in SOURCES:
        if source["kind"] == "html":
            if source["id"] == "html-bag":
                for index, paragraph in enumerate(part for part in source["text"].split("\n") if part.strip()):
                    add(source["id"], paragraph, f"p{index}")
            else:
                # A structural chunk keeps a rule with its exception.
                add(source["id"], source["text"], "rule")
        elif source["kind"] == "csv":
            lines = source["text"].strip().splitlines()
            header = lines[0]
            for index, line in enumerate(lines[1:], start=1):
                if line.startswith("#"):
                    add(source["id"], f"{header} | {line[2:].strip()}", f"footnote{index}")
                else:
                    cells = dict(zip(header.split(","), line.split(",")))
                    add(source["id"], " | ".join(f"{key}={value}" for key, value in cells.items()) + " | footnote: the lowest fare is excluded", f"row{index}")
        elif source["kind"] == "code":
            current = []
            name = None
            start = 1
            for line_no, line in enumerate(source["text"].splitlines(), start=1):
                if line.startswith("def ") and current:
                    add(source["id"], "\n".join(current), f"{name}:{start}")
                    current, name, start = [line], line.split()[1].split("(")[0], line_no
                elif line.startswith("def "):
                    current, name, start = [line], line.split()[1].split("(")[0], line_no
                elif current:
                    current.append(line)
            if current:
                add(source["id"], "\n".join(current), f"{name}:{start}")
        elif source["kind"] == "scan":
            words = captured_words()
            line, line_key = [], None
            for word in words:
                key = (word["block"], word["par"], word["line"])
                if line_key is None:
                    line_key = key
                if key != line_key:
                    add(source["id"], " ".join(item["text"] for item in line), f"line{line_key}")
                    line, line_key = [word], key
                else:
                    line.append(word)
            if line:
                add(source["id"], " ".join(item["text"] for item in line), f"line{line_key}")
    return blocks


def captured_words() -> list[dict]:
    rows = []
    for line in (HERE / "ocr_capture.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12 or parts[0] != "5":
            continue
        rows.append({
            "block": parts[2], "par": parts[3], "line": parts[4],
            "conf": float(parts[10]), "text": parts[11],
        })
    return rows


def windows(blocks, width: int = 24) -> list[dict]:
    produced = []
    for block in blocks:
        words = block["faithful"].split()
        if len(words) <= width:
            produced.append(dict(block))
            continue
        for start in range(0, len(words), width):
            piece = " ".join(words[start:start + width])
            produced.append({**block, "text": piece, "faithful": piece, "location": f"{block['location']}@{start}"})
    return produced


# Twelve tasks, fourteen evidence groups. Phrases are matched against faithful text.
TASKS = [
    {"id": "fee", "query": "change fee lowest fare excluded submission deadline", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [
         {"source": "html-fee", "phrases": ["change fee", "lowest fare is excluded"]},
         {"source": "deadline", "phrases": ["submission deadline"]},
     ]},
    {"id": "table", "query": "saver before 1 May amount 40 footnote", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "csv-fees", "phrases": ["amount=40", "lowest fare is excluded"]}]},
    {"id": "code", "query": "fare_change amount <= cutoff", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "code-fare", "phrases": ["fare_change", "<="]}]},
    {"id": "scan", "query": "change fee forty pounds", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "scan-fee", "phrases": ["change fee", "forty"]}]},
    {"id": "receipt-deadline", "query": "receipts required submission deadline friday", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [
         {"source": "guide-a", "phrases": ["receipts are required"]},
         {"source": "deadline", "phrases": ["submission deadline"]},
     ]},
    {"id": "bag", "query": "cabin bag saver fare", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "html-bag", "phrases": ["cabin bag"]}]},
    {"id": "seats", "query": "eligible note stays with its condition", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "claim-extra", "phrases": ["eligible note", "stays with its condition"]}]},
    {"id": "alone", "query": "narrow question eligible sentence", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "alone", "phrases": ["eligible sentence"]}]},
    {"id": "flex", "query": "flex any date amount", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "csv-fees", "phrases": ["fare=Flex"]}]},
    {"id": "baggage-code", "query": "baggage pieces <=", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "code-fare", "phrases": ["baggage", "<="]}]},
    {"id": "may", "query": "issued before 1 May exception", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "html-fee", "phrases": ["before 1 May"]}]},
    {"id": "friday", "query": "friday receipt requested", "principal": "alice", "tenant": "lakeshore", "as_of": 50,
     "groups": [{"source": "deadline", "phrases": ["Friday"]}]},
]


def scope_of(source_id: str) -> dict:
    source = next(item for item in SOURCES if item["id"] == source_id)
    return source


def eligible(chunk, task) -> bool:
    source = scope_of(chunk["source"])
    start, end = source["valid"]
    if source["withdrawn"]:
        return False
    if source["tenant"] != task["tenant"]:
        return False
    if source["grant"] not in (task["principal"], "public"):
        return False
    if not (start <= task["as_of"] < end):
        return False
    return True
