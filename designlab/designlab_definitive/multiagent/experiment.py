"""Run: python3 -m multiagent.experiment (from companion/designlab_definitive)"""
import json
from . import actors, allocation, negotiation, voting, dynamics, teameval
if __name__ == "__main__":
    plans = {"rebooker": [("seat:LS214:14C", 0, 10), ("desk:agent-3", 5, 15)], "upgrader": [("seat:LS214:14C", 8, 20)],
             "notifier": [("desk:agent-3", 20, 25)]}
    print(json.dumps({
        "actors_vs_shared_state": actors.many(),
        "allocation": allocation.compare(),
        "plan_conflicts": [[list(x), list(y)] for x, y in allocation.plan_conflicts(plans)],
        "version_negotiation_exhaustive": negotiation.exhaustive_versions(),
        "signed_cards": negotiation.tamper_demo(),
        "majority_vote_p0.7": voting.table(),
        "unanimous_but_wrong_k5": {f"rho={r}": voting.unanimous_wrong_share(5, 0.7, r) for r in (0.0, 0.3, 0.6)},
        "herding_mean_imbalance": dynamics.sweep(),
        "team_full_value": teameval.v(teameval.AGENTS), "team_ablation": teameval.ablation(), "team_shapley": teameval.shapley(),
    }, indent=1))
