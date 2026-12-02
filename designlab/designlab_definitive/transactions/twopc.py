"""Two-phase commit, exhaustively, against a naive sequential commit.

A coordinator commits one refund across N participants (for example the payment ledger, the
loyalty ledger and the booking record). The coordinator may crash at any step; a participant may
vote no. We enumerate every (votes, crash point) combination and check atomicity (all participants
end committed or all end aborted) after recovery, and measure how many participants are left
"in doubt" (prepared, holding locks, unable to decide alone) until the coordinator recovers.
"""
from itertools import product

def two_pc(votes, crash_at, coordinator_recovers=True):
    """Steps: 0 send PREPARE, 1 after collecting votes (decision logged?), 2 after sending decision to
    participant i (crash_at = 2 + i). Returns final states and in-doubt count while coordinator is down."""
    n = len(votes)
    state = ["init"] * n
    log = None
    # phase 1
    if crash_at == 0:
        # crashed before anyone prepared; on recovery with no decision record: presumed abort
        return (["aborted"] * n, 0)
    for i, v in enumerate(votes):
        state[i] = "prepared" if v else "aborted"
    decision = "commit" if all(votes) else "abort"
    if crash_at == 1:
        # crashed before forcing the decision to its log: prepared participants are in doubt
        in_doubt = state.count("prepared")
        final = ["aborted" if s in ("prepared", "aborted") else s for s in state] if coordinator_recovers else state
        return (final, in_doubt)
    log = decision                      # decision forced to stable storage
    for i in range(n):
        if crash_at == 2 + i:
            in_doubt = sum(1 for j in range(i, n) if state[j] == "prepared")
            if coordinator_recovers:    # recovery re-sends the logged decision
                for j in range(i, n):
                    if state[j] == "prepared":
                        state[j] = "committed" if log == "commit" else "aborted"
            return (state, in_doubt)
        if state[i] == "prepared":
            state[i] = "committed" if decision == "commit" else "aborted"
    return (state, 0)

def naive(votes, crash_at):
    """Commit at each participant in turn; a 'no' (failure) part way leaves earlier ones committed.
    No log, no recovery protocol."""
    state = ["init"] * len(votes)
    for i, v in enumerate(votes):
        if crash_at == i:
            return state
        state[i] = "committed" if v else "aborted"
        if not v:
            return state
    return state

def atomic(final):
    s = set(x for x in final if x != "init")
    return len(s) <= 1 and not ("committed" in s and "init" in final)

def enumerate_all(n=3):
    res = {"cases": 0, "2pc_violations": 0, "2pc_in_doubt_cases": 0, "2pc_max_in_doubt": 0,
           "2pc_no_recovery_stuck": 0, "naive_violations": 0}
    for votes in product([True, False], repeat=n):
        for crash in [None, 0, 1] + [2 + i for i in range(n)]:
            res["cases"] += 1
            f, d = two_pc(list(votes), crash)
            res["2pc_violations"] += (not atomic(f))
            res["2pc_in_doubt_cases"] += d > 0
            res["2pc_max_in_doubt"] = max(res["2pc_max_in_doubt"], d)
            f2, _ = two_pc(list(votes), crash, coordinator_recovers=False)
            res["2pc_no_recovery_stuck"] += ("prepared" in f2)
        for crash in [None] + list(range(n)):
            f3 = naive(list(votes), crash)
            res["naive_violations"] += (len(set(f3)) > 1 and "committed" in f3)
    return res

def commit_probability(p_up, n):
    """2PC commits only if every participant is reachable and votes yes: availability multiplies."""
    return p_up ** n

def blocked_lock_seconds(in_doubt, recovery_s):
    return in_doubt * recovery_s
