"""Pareto selection across accuracy, latency, cost and risk for candidate agent configurations (hypothetical)."""
CONFIGS = {
    "small+no-verifier": {"accuracy": 0.86, "p95_ms": 900, "cost": 0.004, "risk": 0.020},
    "small+verifier":    {"accuracy": 0.90, "p95_ms": 1300, "cost": 0.006, "risk": 0.006},
    "large+no-verifier": {"accuracy": 0.93, "p95_ms": 2100, "cost": 0.030, "risk": 0.012},
    "large+verifier":    {"accuracy": 0.94, "p95_ms": 2600, "cost": 0.033, "risk": 0.004},
    "router+verifier":   {"accuracy": 0.93, "p95_ms": 1500, "cost": 0.011, "risk": 0.005},
    "large+2 judges":    {"accuracy": 0.93, "p95_ms": 3400, "cost": 0.060, "risk": 0.005},
}
MAXIMIZE = {"accuracy"}

def dominates(a, b):
    better_or_eq = all((a[k] >= b[k]) if k in MAXIMIZE else (a[k] <= b[k]) for k in a)
    strictly = any((a[k] > b[k]) if k in MAXIMIZE else (a[k] < b[k]) for k in a)
    return better_or_eq and strictly

def frontier(configs=CONFIGS):
    return sorted(n for n, c in configs.items() if not any(dominates(o, c) for m, o in configs.items() if m != n))

def choose(constraints, objective="cost", configs=CONFIGS):
    """Pick the frontier point that meets every constraint and is best on the objective."""
    ok = [n for n in frontier(configs) if all((configs[n][k] >= v) if k in MAXIMIZE else (configs[n][k] <= v) for k, v in constraints.items())]
    if not ok: return None
    return min(ok, key=lambda n: configs[n][objective] if objective not in MAXIMIZE else -configs[n][objective])
