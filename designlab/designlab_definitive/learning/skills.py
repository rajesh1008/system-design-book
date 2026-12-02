"""Skill discovery: mine frequent contiguous tool sequences from successful trajectories, then validate.

A candidate skill is a contiguous n-gram of tool calls present in at least `min_support` of successful
trajectories. Maximal candidates (not contained in a longer candidate with the same support) are kept.
Validation is a separate simulation: executing a skill as one tested procedure removes per-step planning
errors for its steps (an assumption stated here: each planned step fails with probability p_plan).
"""
import random
from collections import Counter

def mine(trajs, min_len=3, max_len=6, min_support=0.6):
    ok = [t["steps"] for t in trajs if t["ok"]]; counts = Counter()
    for s in ok:
        seen = set()
        for n in range(min_len, max_len + 1):
            for i in range(len(s) - n + 1): seen.add(tuple(s[i:i + n]))
        counts.update(seen)
    cand = {k: v / len(ok) for k, v in counts.items() if v / len(ok) >= min_support}
    def contained(a, b): return len(a) < len(b) and any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))
    maximal = {k: v for k, v in cand.items() if not any(contained(k, o) and abs(cand[o] - v) < 0.02 for o in cand)}
    return sorted(maximal.items(), key=lambda kv: (-kv[1], -len(kv[0])))

def validate(skill_len, total_steps=8, p_plan=0.02, n=5_000, seed=67):
    rng = random.Random(seed)
    def run(planned_steps): return all(rng.random() >= p_plan for _ in range(planned_steps))
    without = sum(run(total_steps) for _ in range(n)) / n
    with_skill = sum(run(total_steps - skill_len + 1) for _ in range(n)) / n   # the skill is one planned step
    return {"success_without": round(without, 3), "success_with_skill": round(with_skill, 3)}
