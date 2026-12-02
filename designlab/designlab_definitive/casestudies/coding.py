"""Case study 3: a Cursor-like coding agent (architectural analogue). Estimates, and a test-feedback repair loop:
more attempts raise the pass rate but also give wrong patches more chances to slip past incomplete tests.
Synthetic; seeded; standard library only. Every rate is an assumption."""
import random

def estimates(devs=5000, tasks_per_dev_day=30, ctx_tokens=24000, out_tokens=800, price=(1.0, 4.0), cache_hit=0.6, cached_price_frac=0.1):
    tasks = devs * tasks_per_dev_day; tin = tasks * ctx_tokens; tout = tasks * out_tokens
    cost_in = tin * price[0] / 1e6 * ((1 - cache_hit) + cache_hit * cached_price_frac); cost_out = tout * price[1] / 1e6
    return {"agent_tasks_per_day": tasks, "input_tokens_per_day": tin, "model_cost_per_day_usd": round(cost_in + cost_out),
            "cost_per_dev_per_month_usd_22_days": round((cost_in + cost_out) / devs * 22, 2), "peak_tasks_per_s_x3": round(3 * tasks / (8 * 3600), 1)}

def repair_loop(seed=301, tasks=20000, p_correct=0.45, p_fix_given_feedback=0.35, coverage=0.7, review_catch=0.6, attempts=(1, 3, 5, 8)):
    """Each attempt yields a correct patch with p_correct on the first try and p_fix_given_feedback after failing
    tests. A wrong patch fails the tests with probability `coverage`, else it passes them (a test-passing wrong patch).
    The loop stops at the first passing patch or after the attempt budget. Human review then catches review_catch of
    test-passing wrong patches."""
    out = {}
    for k in attempts:
        rng = random.Random(seed); acc_ok = acc_bad = esc = 0; calls = 0
        for _ in range(tasks):
            for a in range(k):
                calls += 1
                ok = rng.random() < (p_correct if a == 0 else p_fix_given_feedback)
                if ok: acc_ok += 1; break
                if rng.random() > coverage:
                    acc_bad += 1; esc += rng.random() > review_catch; break
        acc = acc_ok + acc_bad
        out[f"{k} attempts"] = {"accepted_share": round(acc / tasks, 4), "wrong_among_accepted": round(acc_bad / max(acc, 1), 4),
                                "wrong_after_review_per_1000_accepted": round(1000 * esc / max(acc, 1), 1), "wrong_after_review_per_1000_tasks": round(1000 * esc / tasks, 1), "model_calls_per_task": round(calls / tasks, 2)}
    return out

def experiment():
    return {"estimates": estimates(), "repair_loop": repair_loop(), "repair_loop_coverage_0_9": repair_loop(coverage=0.9)}
