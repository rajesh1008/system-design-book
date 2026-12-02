"""Voting among agents: independent errors versus correlated errors (false consensus).

Each of k agents answers a binary question correctly with probability p. With correlation rho, a shared
failure mode (same base model, same retrieved document) occurs with probability rho, in which case all agents
give the same answer, correct with probability p; otherwise they answer independently.
"""
import random
from math import comb

def majority_independent(k, p):
    return sum(comb(k, j) * p ** j * (1 - p) ** (k - j) for j in range(k // 2 + 1, k + 1))

def majority_correlated(k, p, rho):
    return rho * p + (1 - rho) * majority_independent(k, p)

def unanimous_wrong_share(k, p, rho, n=100_000, seed=97):
    """Among questions where all k agents agree, the share where they are all wrong."""
    rng = random.Random(seed); agree = wrong = 0
    for _ in range(n):
        if rng.random() < rho:
            c = rng.random() < p; votes = [c] * k
        else:
            votes = [rng.random() < p for _ in range(k)]
        if all(votes) or not any(votes):
            agree += 1; wrong += not votes[0]
    return round(wrong / agree, 4), agree

def table(p=0.7, ks=(1, 3, 5, 9), rhos=(0.0, 0.3, 0.6)):
    return {f"rho={r}": {k: round(majority_correlated(k, p, r), 4) for k in ks} for r in rhos}
