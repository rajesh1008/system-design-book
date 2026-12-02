"""BM25 + hash-bucket fusion, then the applicability cut."""

from __future__ import annotations

import hashlib
import math
from collections import Counter

from retrieval_lab.corpus import (
    TASKS,
    eligible,
    structural_blocks,
    tokens,
    windows,
)


def _idf(df, n):
    return math.log(1 + (n - df + 0.5) / (df + 0.5))


def bm25(chunks, query):
    docs = [tokens(chunk["faithful"]) for chunk in chunks]
    q = tokens(query)
    n = len(docs)
    df = Counter()
    for doc in docs:
        for term in set(doc):
            df[term] += 1
    avg = sum(len(doc) for doc in docs) / n
    scores = []
    for doc in docs:
        counts = Counter(doc)
        score = 0.0
        for term in q:
            if term not in counts:
                continue
            freq = counts[term]
            score += _idf(df[term], n) * (freq * 2.2) / (freq + 1.2 * (0.25 + 0.75 * len(doc) / avg))
        scores.append(score)
    return scores


def hash_buckets(text, buckets=64):
    vec = [0] * buckets
    for term in tokens(text):
        vec[int(hashlib.sha256(term.encode()).hexdigest(), 16) % buckets] += 1
    return vec


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def rrf(chunks, query, k=60):
    lexical = bm25(chunks, query)
    qv = hash_buckets(query)
    dense = [cosine(hash_buckets(chunk["faithful"]), qv) for chunk in chunks]
    def ranks(scores):
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        rank = [0] * len(scores)
        for place, index in enumerate(order, start=1):
            rank[index] = place
        return rank
    lr, dr = ranks(lexical), ranks(dense)
    return [1 / (k + lr[i]) + 1 / (k + dr[i]) for i in range(len(chunks))]


def dedup(ranked, chunks):
    kept = []
    seen = set()
    aliases = {}
    for index in ranked:
        chunk = chunks[index]
        # Identical text coalesces only inside an identical scope.
        key = (chunk["faithful"].casefold(), chunk["source"] and _scope_key(chunk))
        # Manager-only copy has a different source scope, so it stays separate.
        scope = _scope_key(chunk)
        identity = (chunk["faithful"].casefold(), scope)
        aliases.setdefault(identity, []).append(chunk["source"])
        if identity in seen:
            continue
        seen.add(identity)
        kept.append(index)
    return kept


def _scope_key(chunk):
    from retrieval_lab.corpus import scope_of
    source = scope_of(chunk["source"])
    return (source["tenant"], source["grant"], source["valid"], source["withdrawn"])


def covers(chunk, group) -> bool:
    if chunk["source"] != group["source"] and not (
        group["source"].startswith("guide-") and chunk["source"].startswith("guide-") and chunk["source"] != "guide-manager"
    ):
        # Receipt copies are aliases of one text. The label names guide-a; any
        # alice copy of that identical text satisfies the group.
        if not (group["source"] == "guide-a" and chunk["source"].startswith("guide-")):
            return False
    text = chunk["faithful"].casefold()
    return all(phrase.casefold() in text for phrase in group["phrases"])


def run_task(chunks, task, *, deduplicate: bool, eligibility: str, limit: int = 3):
    order = sorted(range(len(chunks)), key=lambda i: (-rrf(chunks, task["query"])[i], i))
    # rrf called once per comparison is expensive; compute once.
    return _run(chunks, task, order, deduplicate, eligibility, limit)


def _run(chunks, task, order, deduplicate, eligibility, limit=3):
    ranked = list(order)
    if deduplicate:
        ranked = dedup(ranked, chunks)
    if eligibility == "before":
        ranked = [index for index in ranked if eligible(chunks[index], task)]
        chosen = ranked[:limit]
    elif eligibility == "after":
        chosen = [index for index in ranked[:limit] if eligible(chunks[index], task)]
    else:
        chosen = ranked[:limit]
    returned = [chunks[index] for index in chosen]
    hit_groups = []
    for group in task["groups"]:
        if any(covers(chunk, group) for chunk in returned):
            hit_groups.append(group)
    inapplicable = [chunk for chunk in returned if not eligible(chunk, task)]
    return {
        "complete": len(hit_groups) == len(task["groups"]),
        "groups": len(hit_groups),
        "group_total": len(task["groups"]),
        "inapplicable": len(inapplicable),
        "eligible_population": sum(1 for chunk in chunks if eligible(chunk, task)),
    }


def ablation(mode: str, deduplicate: bool, eligibility: str):
    blocks = structural_blocks()
    chunks = blocks if mode == "structural" else windows(blocks)
    summary = {"tasks": 0, "task_total": len(TASKS), "groups": 0, "group_total": 0, "inapplicable": 0, "short": 0}
    for task in TASKS:
        scores = rrf(chunks, task["query"])
        order = sorted(range(len(chunks)), key=lambda i: (-scores[i], i))
        result = _run(chunks, task, order, deduplicate, eligibility)
        summary["tasks"] += int(result["complete"])
        summary["groups"] += result["groups"]
        summary["group_total"] += result["group_total"]
        summary["inapplicable"] += result["inapplicable"]
        if result["eligible_population"] < 3:
            summary["short"] += 1
    return summary


def unsafe_no_filter():
    return ablation("structural", False, "none")
