"""Readable IVF-Flat over a seeded float32 population. No neural encoder."""

from __future__ import annotations

import random
import struct


def _f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def generate(seed: int = 20261202, n: int = 1536, dim: int = 16, nq: int = 48):
    rng = random.Random(seed)
    vectors = tuple(
        tuple(_f32(rng.uniform(-1.0, 1.0)) for _ in range(dim)) for _ in range(n)
    )
    queries = tuple(
        tuple(_f32(rng.uniform(-1.0, 1.0)) for _ in range(dim)) for _ in range(nq)
    )
    payload = b"".join(struct.pack(f"<{dim}f", *row) for row in vectors)
    return vectors, queries, payload


def _l2(a, b) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b))


def _kmeans(vectors, k: int = 24, iterations: int = 8, seed: int = 20261202):
    rng = random.Random(seed)
    chosen = []
    while len(chosen) < k:
        pick = rng.randrange(len(vectors))
        if pick not in chosen:
            chosen.append(pick)
    centroids = [vectors[index] for index in chosen]
    assignment = [0] * len(vectors)
    for _ in range(iterations):
        for index, vector in enumerate(vectors):
            best_i, best_d = 0, None
            for centroid_id, centroid in enumerate(centroids):
                distance = _l2(vector, centroid)
                if best_d is None or distance < best_d or (distance == best_d and centroid_id < best_i):
                    best_d, best_i = distance, centroid_id
            assignment[index] = best_i
        groups = [[] for _ in range(k)]
        for index, centroid_id in enumerate(assignment):
            groups[centroid_id].append(vectors[index])
        new = []
        for centroid_id, group in enumerate(groups):
            if not group:
                new.append(centroids[centroid_id])
                continue
            dim = len(group[0])
            new.append(tuple(_f32(sum(row[d] for row in group) / len(group)) for d in range(dim)))
        centroids = new
    lists = [[] for _ in range(k)]
    for index, centroid_id in enumerate(assignment):
        lists[centroid_id].append(index)
    return centroids, lists


def exact_neighbors(vectors, query, eligible, k: int = 10):
    scored = sorted(
        (( _l2(query, vectors[index]), index) for index in eligible),
        key=lambda item: (item[0], item[1]),
    )
    return [index for _, index in scored[:k]], len(eligible)


def ivf_search(vectors, centroids, lists, query, probes: int, k: int = 10, eligible=None):
    order = sorted(range(len(centroids)), key=lambda cid: (_l2(query, centroids[cid]), cid))
    chosen = order[:probes]
    candidates = []
    evaluations = len(centroids)
    allowed = None if eligible is None else set(eligible)
    for centroid_id in chosen:
        for index in lists[centroid_id]:
            evaluations += 1
            if allowed is not None and index not in allowed:
                continue
            candidates.append((_l2(query, vectors[index]), index))
    candidates.sort(key=lambda item: (item[0], item[1]))
    return [index for _, index in candidates[:k]], evaluations


def recall(found, truth) -> float:
    if not truth:
        return 1.0
    return len(set(found) & set(truth)) / len(truth)


def evaluate():
    vectors, queries, payload = generate()
    centroids, lists = _kmeans(vectors)
    population = list(range(len(vectors)))
    every = list(range(0, len(vectors), 100))
    rows = []
    for name, probes, eligible in (
        ("exact", None, population),
        ("ivf_1", 1, population),
        ("ivf_4", 4, population),
        ("ivf_12", 12, population),
        ("ivf_24", 24, population),
    ):
        recalls = []
        evals = []
        for query in queries:
            truth, exact_evals = exact_neighbors(vectors, query, eligible)
            if probes is None:
                found, used = truth, exact_evals
            else:
                found, used = ivf_search(vectors, centroids, lists, query, probes, eligible=eligible)
            recalls.append(recall(found, truth))
            evals.append(used)
        rows.append({
            "name": name,
            "mean_recall_at_10": sum(recalls) / len(recalls),
            "mean_distance_evaluations": sum(evals) / len(evals),
        })
    # Global top 80, then the every-hundredth filter.
    post = []
    underfilled = 0
    allowed = set(every)
    for query in queries:
        truth, _ = exact_neighbors(vectors, query, every)
        scored = sorted(((_l2(query, vectors[index]), index) for index in population), key=lambda item: (item[0], item[1]))
        kept = [index for _, index in scored[:80] if index in allowed]
        post.append(recall(kept[:10], truth))
        if len(kept) < 10:
            underfilled += 1
    return {
        "count": len(vectors),
        "dim": len(vectors[0]),
        "queries": len(queries),
        "payload_bytes": len(payload),
        "rows": rows,
        "every_hundredth": len(every),
        "postfilter_mean_recall": sum(post) / len(post),
        "eligible_exact_comparisons": len(every),
        "underfilled_postfilter_queries": underfilled,
    }
