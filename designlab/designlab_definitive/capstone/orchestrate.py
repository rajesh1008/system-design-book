"""Step 6: multi-agent orchestration with a supervisor, typed handoffs, a verifier and compensation.

The job is the Lakeshore disruption case: after a cancelled flight, rebook the passenger, rebook the hotel,
issue a meal voucher and notify the passenger. Rebook, hotel and voucher have external effects.
Each specialist worker returns a handoff object that must match a typed contract. Workers can fail in
three ways (STATED ASSUMPTIONS, per attempt): malformed output 8%, well-formed but wrong 5%, and, for the
effectful steps, an execution failure 4%. In the peer design, agents hand work to each other directly
and each handoff has a 3% chance of bouncing back (A asks B, B asks A).
Designs, each over 2,000 jobs:
  single     one agent does every step in one growing context; its wrong-answer rate rises by 2 points per
             completed step (a stated assumption about long contexts); no contract checks
  peers      specialists hand off to each other; no contract checks; no compensation; loops are cut only
             by a global 12-handoff limit
  supervisor a supervisor runs the steps as a DAG; contracts are validated (malformed output is retried, up
             to 2 times); a verifier on a different model catches 70% of wrong outputs before any effect
             (35% if it shares the worker's model); on an execution failure, completed effects are
             compensated in reverse order (a saga; each undo fails 1% of the time) and the job fails cleanly
Measured: jobs completed correctly, jobs that end with wrong effects applied, jobs that end inconsistent
(some effects applied, others not, and not undone), model calls per job.
"""
import random

STEPS = [("rebook", True, []), ("hotel", True, ["rebook"]), ("voucher", True, ["rebook"]), ("notify", False, ["rebook", "hotel", "voucher"])]
CONTRACT = {"rebook": {"flight": str, "seat": str}, "hotel": {"hotel_id": str, "nights": int},
            "voucher": {"amount": int}, "notify": {"channel": str, "message_id": str}}
P_MALFORMED, P_WRONG, P_EXEC, P_COMP_FAIL = 0.08, 0.05, 0.04, 0.01

def valid(step, out):
    """Typed contract check: required fields with the right types, nothing else."""
    spec = CONTRACT[step]
    return isinstance(out, dict) and set(out) == set(spec) and all(isinstance(out[k], t) for k, t in spec.items())

def worker(step, rng, extra_wrong=0.0):
    """Returns (output, is_wrong). Malformed outputs are dicts with a missing or mistyped field."""
    r = rng.random()
    if r < P_MALFORMED: return {"oops": True}, False
    wrong = rng.random() < P_WRONG + extra_wrong
    out = {k: (t(7) if t is int else f"{step}-{'bad' if wrong else 'ok'}") for k, t in CONTRACT[step].items()}
    return out, wrong

def run_single(rng):
    calls = 0; effects = []; wrong_eff = False
    for i, (step, eff, _) in enumerate(STEPS):
        out, wrong = worker(step, rng, extra_wrong=0.02 * i); calls += 1
        if not valid(step, out): return "failed", calls, effects, wrong_eff        # crashes on a bad handoff, mid-job
        if eff:
            if rng.random() < P_EXEC: return "failed", calls, effects, wrong_eff
            effects.append(step); wrong_eff |= wrong
        elif wrong: wrong_eff = True
    return "done", calls, effects, wrong_eff

def run_peers(rng):
    calls = 0; effects = []; wrong_eff = False; handoffs = 0
    for step, eff, _ in STEPS:
        while rng.random() < 0.03:                                                  # bounced handoff
            handoffs += 1; calls += 1
            if handoffs > 12: return "loop", calls, effects, wrong_eff
        out, wrong = worker(step, rng); calls += 1; handoffs += 1
        if not valid(step, out):
            out, wrong = worker(step, rng); calls += 1                             # the next agent asks once more
            if not valid(step, out): return "failed", calls, effects, wrong_eff
        if eff:
            if rng.random() < P_EXEC: return "failed", calls, effects, wrong_eff
            effects.append(step); wrong_eff |= wrong
        elif wrong: wrong_eff = True
    return "done", calls, effects, wrong_eff

def run_supervisor(rng, verifier_catch=0.70):
    calls = 1; effects = []; wrong_eff = False; done = set()                       # 1 call to plan the DAG
    pending = list(STEPS)
    while pending:
        ready = [s for s in pending if all(d in done for d in s[2])]
        for step, eff, deps in ready:
            for attempt in range(3):
                out, wrong = worker(step, rng); calls += 1
                if not valid(step, out): continue                                  # contract violation: retry
                calls += 1                                                         # verifier call
                if wrong and rng.random() < verifier_catch: continue               # caught before any effect: retry
                break
            else:
                return compensate(effects, rng), calls, effects, False
            if eff:
                if rng.random() < P_EXEC: return compensate(effects, rng), calls, effects, False
                effects.append(step); wrong_eff |= wrong
            elif wrong: wrong_eff = True
            done.add(step); pending.remove((step, eff, deps))
    return "done", calls, effects, wrong_eff

def compensate(effects, rng):
    """Undo completed effects in reverse order (cancel booking, release hotel, void voucher). Each undo fails
    1% of the time (assumption); a failed undo leaves the job inconsistent and goes to a person."""
    for step in reversed(effects):
        if rng.random() < P_COMP_FAIL: return "compensation-failed"
    return "failed-compensated"

def simulate(design, jobs=2000, seed=6, **kw):
    rng = random.Random(seed); f = {"single": run_single, "peers": run_peers, "supervisor": run_supervisor}[design]
    c = {"correct": 0, "wrong_effects": 0, "inconsistent": 0, "failed_clean": 0, "loops": 0}; calls = 0
    for _ in range(jobs):
        status, n, effects, wrong = f(rng, **kw); calls += n
        if status == "done": c["wrong_effects" if wrong else "correct"] += 1
        elif status == "loop": c["loops"] += 1; c["inconsistent"] += bool(effects)
        elif status == "failed-compensated": c["failed_clean"] += 1
        elif status == "compensation-failed": c["inconsistent"] += 1
        elif effects: c["inconsistent"] += 1
        else: c["failed_clean"] += 1
    return {"design": design + (f", verifier catch {kw['verifier_catch']}" if kw else ""), "jobs": jobs,
            **{k: v for k, v in c.items()}, "model_calls_per_job": round(calls / jobs, 2)}

def report():
    return [simulate("single"), simulate("peers"), simulate("supervisor"), simulate("supervisor", verifier_catch=0.35)]
