"""Shared mutable state versus an actor that owns it.

Several agents each try to spend from one travel budget. With shared state, each does read -> check -> write
as separate steps, interleaved by a random scheduler. With an actor, the budget is owned by one actor that
processes one message at a time from its mailbox, so check-and-spend is atomic by construction.
"""
import random
from collections import deque

def shared_state(n_agents=4, spends=5, amount=100, budget=1000, seed=83):
    rng = random.Random(seed); state = {"budget": budget, "spent": 0}
    progs = []
    for a in range(n_agents):
        ops = []
        for _ in range(spends):
            ops += [("read",), ("check",), ("write",)]
        progs.append(deque(ops))
    local = [{} for _ in range(n_agents)]
    while any(progs):
        a = rng.choice([i for i, p in enumerate(progs) if p]); op = progs[a].popleft()[0]
        if op == "read": local[a]["seen"] = state["budget"]
        elif op == "check": local[a]["ok"] = local[a]["seen"] >= amount
        elif op == "write" and local[a]["ok"]:
            state["budget"] = local[a]["seen"] - amount; state["spent"] += amount
    return {"approved_spend": state["spent"], "budget_left": state["budget"], "overspend": max(0, state["spent"] - budget)}

class BudgetActor:
    def __init__(self, budget): self.budget = budget; self.spent = 0; self.mailbox = deque()
    def send(self, msg): self.mailbox.append(msg)
    def run(self):
        replies = []
        while self.mailbox:
            sender, amount = self.mailbox.popleft()
            ok = self.budget >= amount
            if ok: self.budget -= amount; self.spent += amount
            replies.append((sender, ok))
        return replies

def actor_state(n_agents=4, spends=5, amount=100, budget=1000, seed=83):
    rng = random.Random(seed); act = BudgetActor(budget)
    msgs = [(a, amount) for a in range(n_agents) for _ in range(spends)]; rng.shuffle(msgs)
    for m in msgs: act.send(m)
    replies = act.run()
    return {"approved_spend": act.spent, "budget_left": act.budget, "overspend": max(0, act.spent - budget),
            "refused": sum(not ok for _, ok in replies)}

def many(trials=1_000):
    over = sum(shared_state(seed=s)["overspend"] > 0 for s in range(trials))
    over_actor = sum(actor_state(seed=s)["overspend"] > 0 for s in range(trials))
    worst = max(shared_state(seed=s)["approved_spend"] for s in range(trials))
    return {"trials": trials, "shared_state_runs_overspent": over, "actor_runs_overspent": over_actor, "worst_shared_spend": worst}
