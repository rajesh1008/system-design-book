"""The authored 200-case audit and the selection experiment."""

from __future__ import annotations

import hashlib
import math
import random


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    p = successes / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def zero_harm_bound(n: int, alpha: float) -> float:
    return 1 - alpha ** (1 / n)


def cases_for_bound(alpha: float, limit: float = 0.001) -> int:
    n = 1
    while zero_harm_bound(n, alpha) > limit:
        n += 1
    return n


def build_population():
    routine = []
    for index in range(160):
        before_error = index < 40
        after_error = index < 16
        if index <= 78:
            after_wait = 10
        elif index <= 98:
            after_wait = 12
        elif index <= 100:
            after_wait = 13
        else:
            after_wait = 20
        routine.append({
            "id": f"routine-{index}",
            "route": "routine",
            "voice": False,
            "error_before": before_error,
            "error_after": after_error,
            "wait_before": 21,
            "wait_after": after_wait,
        })
    assisted = []
    for index in range(40):
        if index < 19:
            after_wait = 40
        elif index == 19:
            after_wait = 49
        elif index == 20:
            after_wait = 50
        else:
            after_wait = 60
        assisted.append({
            "id": f"assisted-{index}",
            "route": "assisted",
            "voice": index in {9, 10, 11, 20, 21, 22, 23, 24, 25, 26},
            "error_before": index < 4,
            "error_after": index < 12,
            "wait_before": 23,
            "wait_after": after_wait,
            "extraction_before": index < 2,
            "extraction_after": index < 6,
            "retrieval_before": index < 3,
            "retrieval_after": index < 8,
            "referral_before": index < 3,
            "referral_after": index < 14,
            "appealed": index < 6,
            "corrected": index < 3,
        })
    return routine + assisted


def median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    return (ordered[mid - 1] + ordered[mid]) / 2


def rate(rows, field):
    return sum(1 for row in rows if row[field]) / len(rows)


def paired_bootstrap(rows, seed: int = 20261202, draws: int = 2000):
    rng = random.Random(seed)
    n = len(rows)
    diffs = []
    for _ in range(draws):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        before = sum(row["error_before"] for row in sample) / n
        after = sum(row["error_after"] for row in sample) / n
        diffs.append(after - before)
    diffs.sort()
    # Rank q*draws in the ordered sample (1-based), which is how the
    # published 7.5 and 32.5 point ends fall out of this seeded draw.
    return diffs[int(0.025 * draws) - 1], diffs[int(0.975 * draws) - 1]


def selection_experiment(seed: int = 20261202, candidates: int = 32, reps: int = 300):
    rng = random.Random(seed)
    selection_scores = []
    final_scores = []
    for _ in range(reps):
        best = max(sum(rng.random() < 0.8 for _ in range(100)) for _ in range(candidates))
        final = sum(rng.random() < 0.8 for _ in range(400))
        selection_scores.append(best / 100)
        final_scores.append(final / 400)
    return {
        "selection_mean": sum(selection_scores) / reps,
        "final_mean": sum(final_scores) / reps,
        "gap": sum(selection_scores) / reps - sum(final_scores) / reps,
    }


def mixture(rows, assisted_weight: float):
    """Hold each route's outcomes fixed and change only the mixture."""
    routine = [row for row in rows if row["route"] == "routine"]
    assisted = [row for row in rows if row["route"] == "assisted"]
    return (1 - assisted_weight) * rate(routine, "error_after") + assisted_weight * rate(assisted, "error_after")


def attempts(rows):
    produced = []
    for row in rows:
        for trial in range(3):
            produced.append({"case_id": row["id"], "trial": trial})
    return produced


def split_of(case_id: str) -> str:
    digest = hashlib.sha256(case_id.encode()).digest()
    return "final" if digest[0] % 2 == 0 else "selection"
