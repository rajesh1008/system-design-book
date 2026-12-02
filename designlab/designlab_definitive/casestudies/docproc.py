"""Case study 19: an intelligent document-processing and decision platform. Straight-through processing (STP)
against errors as the confidence threshold moves, with and without cross-field validation rules, and review load.
Synthetic; seeded; standard library only. Every rate is an assumption."""
import random

def run(seed=1901, docs=40000, fields=10, p_field_err=0.03, thresholds=(0.85, 0.90, 0.95), rule_catch=0.6, review_min=4.0):
    """Each field is extracted with error probability p_field_err. Confidence is higher for correct fields than for
    wrong ones but overlaps (assumed beta distributions). A document goes straight through if every field's
    confidence is above the threshold and (if enabled) cross-field rules pass; rules catch 60% of documents with an
    error (totals that do not add up, dates out of order, IDs failing checksums)."""
    out = {}
    for rules in (False, True):
        for t in thresholds:
            rng = random.Random(seed); stp = stp_bad = 0
            for _ in range(docs):
                bad = False; low = False
                for _ in range(fields):
                    err = rng.random() < p_field_err
                    conf = rng.betavariate(40, 1) if not err else rng.betavariate(6, 2.5)
                    bad |= err; low |= conf < t
                if low: continue
                if rules and bad and rng.random() < rule_catch: continue
                stp += 1; stp_bad += bad
            review = docs - stp
            out[f"{'rules' if rules else 'no rules'}, threshold {t}"] = {"stp_share": round(stp / docs, 4), "error_docs_in_stp_per_1000": round(1000 * stp_bad / max(stp, 1), 1),
                                                                       "review_hours_per_day_at_40k_docs": round(review * review_min / 60)}
    return out

def experiment():
    return {"stp": run()}
