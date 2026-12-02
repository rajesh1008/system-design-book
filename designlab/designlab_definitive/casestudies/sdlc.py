"""Case study 20: an agentic SDLC automation platform. Agent-authored changes pass through gates; measures the
change failure rate in production, human review hours and review queue wait (M/M/c, Erlang C).
Synthetic; seeded; standard library only. Every rate is an assumption."""
import math, random

def erlang_c_wait(lam, mu, c):
    a = lam / mu; rho = a / c
    if rho >= 1: return float("inf")
    s = sum(a ** k / math.factorial(k) for k in range(c)); last = a ** c / math.factorial(c) / (1 - rho)
    pw = last / (s + last); return pw / (c * mu - lam)

def run(seed=2001, changes=20000, p_defect=0.15, unit_catch=0.6, agent_review_catch=0.4, corr=0.5, human_catch=0.5, canary_catch=0.7,
        changes_per_day=400, review_h=0.4, reviewers=(21, 23, 26)):
    configs = {"agent gates only": ("unit", "agent"), "agent gates + human review": ("unit", "agent", "human"),
               "agent gates + human review + canary": ("unit", "agent", "human", "canary")}
    out = {}
    for name, gates in configs.items():
        rng = random.Random(seed); prod_fail = 0
        for _ in range(changes):
            if rng.random() >= p_defect: continue
            caught = False; unit_missed = False
            for g in gates:
                if g == "unit": caught = rng.random() < unit_catch; unit_missed = not caught
                elif g == "agent":   # an agent reviewer shares blind spots with the authoring agent with probability corr
                    caught = (rng.random() >= corr) and rng.random() < agent_review_catch
                elif g == "human": caught = rng.random() < human_catch
                elif g == "canary": caught = rng.random() < canary_catch
                if caught: break
            prod_fail += not caught
        out[name] = {"change_failure_rate": round(prod_fail / changes, 4)}
    hours = changes_per_day * review_h
    for c in reviewers:
        lam = changes_per_day / 8.0; mu = 1 / review_h    # per working hour
        w = erlang_c_wait(lam, mu, c)
        out[f"review queue, {c} reviewers"] = {"utilization": round(lam / (mu * c), 2), "mean_wait_h": (round(w, 2) if w != float("inf") else "unbounded")}
    out["human_review_hours_per_day"] = hours
    return out

def experiment():
    return {"pipeline": run()}
