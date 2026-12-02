"""Human workload estimation for an approval queue with the Erlang C (M/M/c) model.

lam: approvals arriving per hour; aht_min: mean handling time in minutes; c: reviewers on shift.
Assumes Poisson arrivals and exponential handling times; real queues are burstier, so treat results as a floor.
"""
import math

def erlang_c(c, a):
    """Probability an arrival waits, offered load a = lam * aht (in erlangs)."""
    if a >= c:
        return 1.0
    s = sum(a ** k / math.factorial(k) for k in range(c))
    top = a ** c / math.factorial(c) * c / (c - a)
    return top / (s + top)

def service_level(c, lam, aht_min, t_min):
    a = lam * aht_min / 60.0
    if a >= c:
        return 0.0
    return 1 - erlang_c(c, a) * math.exp(-(c - a) * t_min / aht_min)

def mean_wait_min(c, lam, aht_min):
    a = lam * aht_min / 60.0
    if a >= c: return math.inf
    return erlang_c(c, a) * aht_min / (c - a)

def reviewers_needed(lam, aht_min, t_min, target):
    c = max(1, math.ceil(lam * aht_min / 60.0))
    while service_level(c, lam, aht_min, t_min) < target:
        c += 1
    return c
