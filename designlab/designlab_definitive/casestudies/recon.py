"""Case study 17: a multi-agent enterprise finance and reconciliation system. Bank lines are matched to ledger
entries by deterministic rules, then by a matching agent; a checker agent reviews each proposed match before posting.
Compares rules only, a single agent, a maker-checker pair with independent errors and a pair that shares the
same failure modes (same model and prompt family). Synthetic; seeded; standard library only. Rates are assumptions."""
import random

def estimates(lines_per_day=250_000, rule_share=0.70, tokens=(2500, 300), price=(1.0, 4.0), checker=True):
    agent = lines_per_day * (1 - rule_share); calls = agent * (2 if checker else 1)
    cost = calls * (tokens[0] * price[0] + tokens[1] * price[1]) / 1e6
    return {"lines_per_day": lines_per_day, "lines_to_agents": round(agent), "model_calls": round(calls), "model_cost_per_day_usd": round(cost)}

def run(seed=1701, lines=50000, p_rule=0.70, p_hard=0.10, maker_err=0.04, checker_miss=0.30, corr=0.0):
    """p_rule: lines matched exactly by reference and amount (rules are assumed error-free on these).
    Of the rest, p_hard have no correct match in the ledger (true exceptions). The maker proposes a match with
    error rate maker_err on matchable lines and proposes a wrong match on 50% of hard lines. The checker
    flags a wrong proposal unless it misses (checker_miss); with correlation corr, a wrong proposal that came from
    a shared failure mode is missed with probability corr + (1-corr)*checker_miss."""
    rng = random.Random(seed); r = {"rules only": [0, 0, 0], "single agent": [0, 0, 0], "maker-checker independent": [0, 0, 0],
                                    "maker-checker correlated": [0, 0, 0]}   # auto-posted, wrong postings, to humans
    for _ in range(lines):
        if rng.random() < p_rule:
            for k in r: r[k][0] += 1
            continue
        hard = rng.random() < p_hard
        wrong = (rng.random() < 0.5) if hard else (rng.random() < maker_err)
        proposed = (not hard) or wrong                    # on hard lines the maker either abstains or proposes a wrong match
        r["rules only"][2] += 1
        if not proposed:
            for k in ("single agent", "maker-checker independent", "maker-checker correlated"): r[k][2] += 1
            continue
        r["single agent"][0] += 1; r["single agent"][1] += wrong
        u = rng.random()
        for k, c in (("maker-checker independent", 0.0), ("maker-checker correlated", corr)):
            missed = (u < c + (1 - c) * checker_miss) if wrong else (u < 0.03)   # checker rejects 3% of correct matches
            if wrong and missed or (not wrong and not missed): r[k][0] += 1; r[k][1] += wrong
            else: r[k][2] += 1
    return {k: {"auto_posted_share": round(v[0] / lines, 4), "wrong_postings": v[1], "to_humans": v[2]} for k, v in r.items()}

def per_agent_posting(r, lines=50000):
    """Wrong postings as a share of lines posted automatically by agents (excluding rule matches)."""
    rule = r["rules only"]["auto_posted_share"] * lines
    return {k: (round(v["wrong_postings"] / (v["auto_posted_share"] * lines - rule), 4) if k != "rules only" else 0.0) for k, v in r.items()}

def checker_sweep(misses=(0.3, 0.2, 0.1)):
    out = {}
    for m in misses:
        r = run(checker_miss=m, corr=0.6); ind = r["maker-checker independent"]
        out[f"checker miss {m}"] = {"wrong_postings": ind["wrong_postings"], "auto_posted_share": ind["auto_posted_share"],
                                    "wrong_per_agent_posting": per_agent_posting(r)["maker-checker independent"]}
    return out

def experiment():
    r = run(corr=0.6)
    return {"estimates": estimates(), "matching": r, "wrong_per_agent_posting": per_agent_posting(r), "checker_sweep": checker_sweep()}
