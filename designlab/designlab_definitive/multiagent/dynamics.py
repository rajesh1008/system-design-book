"""Emergent instability: agents choosing between two equivalent tool endpoints by last observed latency.

Latency of an endpoint grows with its load. If every agent switches to whichever endpoint looked faster last
round, the population herds and oscillates. Damping (each agent switches only with probability q) and
jitter remove the oscillation. Measured as the mean absolute load imbalance over the last 100 rounds.
"""
import random

def simulate(n=100, rounds=200, switch_prob=1.0, seed=101):
    rng = random.Random(seed); choice = [rng.randint(0, 1) for _ in range(n)]; imb = []
    for t in range(rounds):
        load = [choice.count(0), choice.count(1)]
        lat = [20 + 2.0 * load[0], 20 + 2.0 * load[1]]
        better = 0 if lat[0] < lat[1] else 1
        for i in range(n):
            if choice[i] != better and rng.random() < switch_prob: choice[i] = better
        if t >= rounds - 100: imb.append(abs(load[0] - load[1]))
    return round(sum(imb) / len(imb), 2)

def sweep():
    return {f"switch_prob={q}": simulate(switch_prob=q) for q in (1.0, 0.5, 0.2, 0.05)}

def trace(n=100, rounds=60, switch_prob=1.0, seed=101):
    """Load on endpoint 0 per round (for the figure)."""
    rng = random.Random(seed); choice = [rng.randint(0, 1) for _ in range(n)]; out = []
    for _ in range(rounds):
        load0 = choice.count(0); out.append(load0)
        better = 0 if load0 < n - load0 else 1
        for i in range(n):
            if choice[i] != better and rng.random() < switch_prob: choice[i] = better
    return out
