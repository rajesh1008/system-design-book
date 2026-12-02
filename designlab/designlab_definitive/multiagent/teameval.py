"""Evaluating a team: end-to-end success, leave-one-out ablation and exact Shapley values.

Team value v(S) = success rate of a run using only the agents in S (a stated synthetic value function with an
interaction: the checker helps only when the writer is present, and the researcher's value is larger with the writer).
"""
from itertools import combinations
from math import factorial

AGENTS = ("researcher", "writer", "checker", "formatter")

def v(S):
    S = set(S); base = 0.30
    if "writer" in S: base += 0.25
    if "researcher" in S: base += 0.10 + (0.10 if "writer" in S else 0)
    if "checker" in S and "writer" in S: base += 0.15
    if "formatter" in S: base += 0.02
    return round(min(base, 1.0), 4)

def ablation():
    full = v(AGENTS); return {a: round(full - v([b for b in AGENTS if b != a]), 4) for a in AGENTS}

def shapley():
    n = len(AGENTS); out = {}
    for a in AGENTS:
        others = [b for b in AGENTS if b != a]; s = 0.0
        for r in range(n):
            for S in combinations(others, r):
                w = factorial(r) * factorial(n - r - 1) / factorial(n)
                s += w * (v(S + (a,)) - v(S))
        out[a] = round(s, 4)
    return out
