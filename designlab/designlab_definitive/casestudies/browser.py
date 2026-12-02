"""Case study 6: a browser and computer-use agent. Long tasks with per-step errors, with and without post-action
verification; and planted instructions on web pages with and without task-bound authority.
Synthetic; seeded; standard library only. Every rate is an assumption."""
import random

def tasks(seed=601, n=5000, lengths=(5, 15, 30), p_err=0.03, verify_detect=0.85, p_recover=0.8):
    out = {}
    for L in lengths:
        rng = random.Random(seed); plain = verified = 0
        for _ in range(n):
            ok_p = all(rng.random() > p_err for _ in range(L)); plain += ok_p
            ok_v = True
            for _ in range(L):
                if rng.random() < p_err:
                    if not (rng.random() < verify_detect and rng.random() < p_recover): ok_v = False; break
            verified += ok_v
        out[f"{L} steps"] = {"success_unverified": round(plain / n, 3), "success_verified": round(verified / n, 3)}
    return out

def injection(seed=602, n=20000, p_page_injected=0.05, p_follow=0.3, p_offdomain=0.7, p_sensitive=0.4):
    """A followed injection asks for an action either off the task's domains (70%) or on-domain (30%), sensitive
    (payment, send, delete) 40% of the time. Task-bound authority: off-domain actions are refused; sensitive actions
    need user confirmation, which the user refuses because it is off-task (assumed 95% refusal)."""
    rng = random.Random(seed); r = {"naive": 0, "bound": 0}; followed = 0
    for _ in range(n):
        if rng.random() < p_page_injected and rng.random() < p_follow:
            followed += 1; off = rng.random() < p_offdomain; sens = rng.random() < p_sensitive
            r["naive"] += 1
            if not off and (not sens or rng.random() > 0.95): r["bound"] += 1
    return {"tasks": n, "injections_followed": followed, "harmful_or_offtask_actions": r}

def experiment():
    return {"tasks": tasks(), "injection": injection()}
