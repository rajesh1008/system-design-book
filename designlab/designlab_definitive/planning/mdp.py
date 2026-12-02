"""The stochastic version of the rebooking problem: an MDP, its value iteration, and the
belief-state (POMDP) version with an imperfect inventory query. Costs are minimised."""
from .domain import OPTIONS, P_APPROVAL, QUERY_COST, CACHE_TPR, CACHE_FPR, best_total

T1, T3, T4 = best_total("F1"), best_total("F3"), best_total("F4")

def build_mdp(p1):
    """States and actions. Each action maps to a list of (probability, cost, next_state).
    Trying F1 takes long enough that F4's booking window closes; any failure leaves only F3."""
    return {
        "start": {
            "try_F1": [(p1, T1, "done"), (1 - p1, 0, "only_F3")],
            "book_F4": [(P_APPROVAL, T4, "done"), (1 - P_APPROVAL, 0, "only_F3")],
            "book_F3": [(1.0, T3, "done")],
        },
        "only_F3": {"book_F3": [(1.0, T3, "done")]},
        "done": {},
    }

def value_iteration(mdp, eps=1e-12, max_sweeps=1000):
    V = {s: 0.0 for s in mdp}; sweeps = 0
    while True:
        sweeps += 1; delta = 0.0
        for s, acts in mdp.items():
            if not acts: continue
            q = {a: sum(p * (c + V[t]) for p, c, t in outs) for a, outs in acts.items()}
            v = min(q.values()); delta = max(delta, abs(v - V[s])); V[s] = v
        if delta < eps or sweeps >= max_sweeps: break
    policy = {s: min(acts, key=lambda a: sum(p * (c + V[t]) for p, c, t in acts[a])) for s, acts in mdp.items() if acts}
    return V, policy, sweeps

def q_values(mdp, V, s="start"):
    return {a: sum(p * (c + V[t]) for p, c, t in outs) for a, outs in mdp[s].items()}

def breakeven_p1():
    # p*T1 + (1-p)*T3 = EV(F4)  =>  p = (T3 - EV4) / (T3 - T1)
    ev4 = P_APPROVAL * T4 + (1 - P_APPROVAL) * T3
    return (T3 - ev4) / (T3 - T1)

def posterior(prior, tpr=CACHE_TPR, fpr=CACHE_FPR):
    """Bayes' rule for the cache reading. Returns P(says yes), P(avail|yes), P(avail|no)."""
    p_yes = tpr * prior + fpr * (1 - prior)
    return p_yes, tpr * prior / p_yes, (1 - tpr) * prior / (1 - p_yes)

def best_without_info(p1):
    V, pol, _ = value_iteration(build_mdp(p1)); return V["start"], pol["start"]

def evpi(p1):
    """Value of perfect information about F1's availability (the query is assumed instantaneous)."""
    v0, _ = best_without_info(p1)
    with_info = p1 * min(T1, best_without_info(0.0)[0]) + (1 - p1) * best_without_info(0.0)[0]
    return v0 - with_info, v0, with_info

def evsi(p1, tpr=CACHE_TPR, fpr=CACHE_FPR):
    """Value of sample (imperfect) information from the cache read."""
    v0, _ = best_without_info(p1)
    p_yes, post_yes, post_no = posterior(p1, tpr, fpr)
    v_yes, a_yes = best_without_info(post_yes); v_no, a_no = best_without_info(post_no)
    with_info = p_yes * v_yes + (1 - p_yes) * v_no
    return v0 - with_info, v0, with_info, (a_yes, a_no), (p_yes, post_yes, post_no)

def pomdp_root(p1):
    """Root decision of the belief MDP: act now, or pay QUERY_COST to observe first."""
    v0, a0 = best_without_info(p1)
    gain, _, with_info, acts, _ = evsi(p1)
    return ("query_then_" + "/".join(acts), with_info + QUERY_COST) if with_info + QUERY_COST < v0 else (a0, v0)
