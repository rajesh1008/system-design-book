"""Run: python3 -m learning.experiment (from companion/designlab_definitive)"""
import json
from . import trajectories, clustering, skills, offpolicy, selection, forgetting
if __name__ == "__main__":
    T = trajectories.generate()
    mined = skills.mine(T)
    print(json.dumps({
        "trajectories": {"total": len(T), "failed": sum(not t["ok"] for t in T)},
        "clustering_by_threshold": {th: clustering.report(T, th) for th in (0.2, 0.3, 0.5, 0.7)},
        "skills_mined_top5": [{"steps": list(k), "support": round(v, 3)} for k, v in mined[:5]],
        "planted_skill": {"steps": list(trajectories.CHANGE_SKILL), "found": any(k == trajectories.CHANGE_SKILL for k, _ in mined), "support": round(dict(mined).get(trajectories.CHANGE_SKILL, 0), 3), "rank": [k for k, _ in mined].index(trajectories.CHANGE_SKILL) + 1 if trajectories.CHANGE_SKILL in dict(mined) else None, "candidates": len(mined)},
        "skill_validation": skills.validate(len(trajectories.CHANGE_SKILL)),
        "off_policy": offpolicy.evaluate(),
        "winners_curse": selection.winners_curse(),
        "promotion_gate_exhaustive": selection.gate_exhaustive(),
        "forgetting": forgetting.experiment(),
    }, indent=1))
