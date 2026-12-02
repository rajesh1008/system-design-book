"""Run: python3 -m interaction.experiment (from companion/designlab_definitive)"""
import json
from . import workload, delegation, review, progress
if __name__ == "__main__":
    print(json.dumps({
        "erlang_120ph_4min_2min": [{"reviewers": c, "answered_within_2min": round(workload.service_level(c, 120, 4, 2), 3),
                                    "mean_wait_min": round(workload.mean_wait_min(c, 120, 4), 2)} for c in range(9, 14)],
        "reviewers_needed": {"120ph_80pct": workload.reviewers_needed(120, 4, 2, 0.8), "240ph_80pct": workload.reviewers_needed(240, 4, 2, 0.8),
                             "120ph_95pct": workload.reviewers_needed(120, 4, 2, 0.95)},
        "delegation_exhaustive": delegation.exhaustive_check(),
        "evidence_levels": {"196_of_200": delegation.evidence_level(196, 200, 0), "990_of_1000": delegation.evidence_level(990, 1000, 0),
                            "990_of_1000_with_incident": delegation.evidence_level(990, 1000, 1), "150_of_150": delegation.evidence_level(150, 150, 0)},
        "review_model": {"recommendation_shown": review.run(), "catch_trials_1pct": review.run(catch_rate=0.01),
                         "catch_trials_3pct": review.run(catch_rate=0.03), "evidence_first_no_recommendation": review.run(show_reco=False)},
        "progress": {"from_start": progress.quantiles(), "after_approval": progress.quantiles(done=4),
                     "promise_p50_kept": progress.promise_kept("p50"), "promise_p90_kept": progress.promise_kept("p90")},
    }, indent=1))
