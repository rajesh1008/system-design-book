"""Run: python3 -m casestudies.experiment (from companion/designlab_definitive)"""
import json
from . import science, marketplace
if __name__ == "__main__":
    ex = marketplace.explore()
    print(json.dumps({
        "cs09_discoveries_200_tests_20_real": science.discovery_study(),
        "cs09_provenance": science.provenance_demo(), "cs09_estimates": science.estimates(),
        "cs12_escrow": {k: v for k, v in ex.items() if k != "violations"}, "cs12_escrow_violations": len(ex["violations"]),
        "cs12_escrow_paths": marketplace.paths_to_terminal(),
        "cs12_reputation": marketplace.reputation_study(), "cs12_estimates": marketplace.estimates(),
    }, indent=1))
