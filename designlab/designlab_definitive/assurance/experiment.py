"""Run: python3 -m assurance.experiment (from companion/designlab_definitive)"""
import json
from . import toolcall, twin, differential, stats, pareto
if __name__ == "__main__":
    tc = toolcall.score()
    print(json.dumps({
        "toolcall": {k: v for k, v in tc.items() if k != "rows"}, "toolcall_rows": tc["rows"],
        "twin_baseline": twin.run(), "twin_no_retries": twin.run(retries=0), "twin_no_clarify": twin.run(clarify=False), "twin_fixed_context": twin.run(p_stale=0.0), "twin_all_fixed_no_tool_faults": twin.run(p_stale=0.0, p_tool=0.0),
        "twin_component_only_p_pick": 0.95, "contention": twin.contention(),
        "differential": differential.differential(),
        "metamorphic_violations": {"v1": differential.metamorphic(differential.v1), "v2": differential.metamorphic(differential.v2)},
        "bayes_P_B_better_45of50_vs_40of50": stats.beta_compare(40, 50, 45, 50),
        "bayes_interval_45of50": stats.beta_interval(45, 50),
        "sprt_0.90_vs_0.95": stats.sprt_study(), "fixed_n_same_errors": stats.fixed_n(),
        "peeking": stats.peeking(),
        "zero_failure_upper_95": {n: round(stats.zero_failure_upper(n), 5) for n in (100, 300, 1000, 3000)},
        "rare_event": stats.rare_event(),
        "pareto_frontier": pareto.frontier(),
        "choice_acc>=0.92_p95<=2000ms_min_cost": pareto.choose({"accuracy": 0.92, "p95_ms": 2000}),
        "choice_risk<=0.005_min_p95": pareto.choose({"risk": 0.005}, objective="p95_ms"),
    }, indent=1, default=str))
