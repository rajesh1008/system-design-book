"""Long-horizon error accumulation, calibration, abstention thresholds and reasoning budgets."""
from math import comb

def chain_success(p, n): return p ** n

def steps_for_target(p, target):
    """Largest n with p**n >= target."""
    import math
    return math.floor(math.log(target) / math.log(p))

def chain_success_with_checks(p, n, recall, repair_success):
    """Each step fails with 1-p; a verifier catches a failure with `recall`; a caught failure is
    repaired with probability `repair_success`. Undetected or unrepaired failures sink the chain."""
    per_step = p + (1 - p) * recall * repair_success
    return per_step ** n

def majority_accuracy(q, k):
    """P(majority of k independent votes is right), k odd, per-vote accuracy q (binary task)."""
    return sum(comb(k, i) * q ** i * (1 - q) ** (k - i) for i in range(k // 2 + 1, k + 1))

def choose_k(q, value_correct, cost_per_sample, ks=(1, 3, 5, 7, 9, 11, 15, 21)):
    """Adaptive budget: the k maximising expected value minus sampling cost (independence assumed)."""
    return max(ks, key=lambda k: majority_accuracy(q, k) * value_correct - k * cost_per_sample)

def act_threshold(loss_wrong, cost_escalate):
    """Act iff (1-p)*L < C_h, i.e. p > 1 - C_h/L."""
    return 1 - cost_escalate / loss_wrong

def should_clarify(p, p_after, loss_wrong, cost_question):
    return (1 - p) * loss_wrong - (1 - p_after) * loss_wrong > cost_question

def ece(confidences, correct, bins=10):
    """Expected calibration error with equal-width bins (Guo et al. 2017, eq. 3)."""
    n = len(confidences); total = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(confidences) if (lo < c <= hi) or (b == 0 and c == 0)]
        if not idx: continue
        acc = sum(correct[i] for i in idx) / len(idx); conf = sum(confidences[i] for i in idx) / len(idx)
        total += len(idx) / n * abs(acc - conf)
    return total
