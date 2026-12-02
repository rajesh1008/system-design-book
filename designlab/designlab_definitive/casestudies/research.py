"""Case study 4: a Perplexity-like deep research system (architectural analogue). Search budget against coverage of
key facts and cost; and a citation checker against unsupported claims.
Synthetic; seeded; standard library only. Every rate is an assumption."""
import random

def coverage(seed=401, questions=2000, facts=8, budgets=(5, 10, 20, 40), cost_per_search=0.004, tokens_per_source=3000, price_in=1.0):
    """Each key fact is found by a single search with its own probability (some facts are easy, some are rare)."""
    out = {}
    for b in budgets:
        rng = random.Random(seed); found = 0
        for _ in range(questions):
            for _ in range(facts):
                p = rng.choice((0.4, 0.2, 0.1, 0.05))
                found += rng.random() < 1 - (1 - p) ** b
        cost = b * cost_per_search + b * 2 * tokens_per_source * price_in / 1e6   # two sources read per search
        out[f"{b} searches"] = {"key_fact_coverage": round(found / (questions * facts), 3), "cost_per_question_usd": round(cost, 3)}
    return out

def citations(seed=402, reports=2000, claims=25, p_misattrib=0.08, p_unsupported=0.04, recall=0.9, false_flag=0.05):
    """A claim may cite a source that does not support it (misattribution) or have no source (unsupported). The
    checker compares each claim with its cited passage (entailment check) and flags; flagged claims are rewritten
    or removed. Its recall and false-flag rates are assumptions to be measured on a labeled set in production."""
    rng = random.Random(seed); bad_before = bad_after = ok_removed = total = 0
    for _ in range(reports * claims):
        total += 1; r = rng.random(); bad = r < p_misattrib + p_unsupported
        bad_before += bad
        if bad: bad_after += rng.random() > recall
        else: ok_removed += rng.random() < false_flag
    return {"claims": total, "unsupported_or_misattributed_before": round(bad_before / total, 4), "after_checker": round(bad_after / total, 4),
            "good_claims_flagged": round(ok_removed / total, 4)}

def experiment():
    return {"coverage": coverage(), "citations": citations()}
