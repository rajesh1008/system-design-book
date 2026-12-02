"""Exact stale-read probabilities for leaderless quorums (uniformly random replica choice)."""
from fractions import Fraction
from itertools import combinations
from math import comb

def p_stale(n, w, r):
    """Probability that a read quorum of size r misses every replica in a write quorum of size w."""
    if r + w > n:
        return Fraction(0)
    return Fraction(comb(n - w, r), comb(n, r))

def p_stale_enumerated(n, w, r):
    reps = range(n); total = miss = 0
    for wq in combinations(reps, w):
        for rq in combinations(reps, r):
            total += 1
            miss += not set(wq) & set(rq)
    return Fraction(miss, total)

if __name__ == "__main__":
    for n, w, r in [(3,1,1),(3,2,1),(3,2,2),(5,2,2),(5,3,3),(5,1,3)]:
        print(n, w, r, p_stale(n, w, r), float(p_stale(n, w, r)))
