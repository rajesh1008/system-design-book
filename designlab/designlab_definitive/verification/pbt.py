"""Property-based testing with shrinking, model-based testing and runtime monitoring,
all on the implementation in impl.py. Standard library only (no Hypothesis)."""
import random
from .impl import Env, ContractViolation
from .monitor import Monitor
from . import model

def run(schedule, **flags):
    """Execute a schedule of action names; skip those not enabled. Returns (env, failure or None, executed)."""
    env = Env(**flags); mon = Monitor(); seen = 0; executed = []
    try:
        for name in schedule:
            if env.act(name):
                executed.append(name)
                for e in env.events[seen:]: mon.observe(e)
                seen = len(env.events)
                if env.quiescent(): mon.observe(("quiescent",))
                if mon.violations: return env, ("monitor", mon.violations[0]), executed
    except ContractViolation as cv:
        return env, ("contract", str(cv)), executed
    return env, None, executed

def random_schedule(rng, flags, length=40):
    env = Env(**flags); names = env.actions(); return [rng.choice(names) for _ in range(length)]

def shrink(schedule, flags):
    """Greedy delta debugging: drop steps while the failure persists."""
    cur = list(schedule); changed = True
    while changed:
        changed = False
        for i in range(len(cur)):
            cand = cur[:i] + cur[i + 1:]
            if run(cand, **flags)[1]: cur = cand; changed = True; break
    return run(cur, **flags)[2], run(cur, **flags)[1]

def pbt(flags, runs=5000, seed=24):
    rng = random.Random(seed)
    for k in range(1, runs + 1):
        sch = random_schedule(rng, flags)
        _, fail, _ = run(sch, **flags)
        if fail:
            small, f2 = shrink(sch, flags)
            return {"failed_at_run": k, "failure": f2, "shrunk": small}
    return {"failed_at_run": None, "runs": runs}

def mbt(flags, model_cfg, runs=2000, seed=7):
    """Drive implementation and model in lockstep; the implementation's abstract state must be a
    model successor reached by the same action, at every step."""
    rng = random.Random(seed)
    for k in range(1, runs + 1):
        env = Env(**flags); s = model.init(model_cfg)
        if env.abstract() != s: return {"diverged_at_run": k, "step": "init"}
        trace = []
        for _ in range(40):
            name = rng.choice(env.actions()); before = env.abstract()
            try: ran = env.act(name)
            except ContractViolation as cv: return {"diverged_at_run": k, "trace": trace + [name], "why": str(cv)}
            if not ran: continue
            trace.append(name)
            succ = {a: t for a, t in model.successors(before, model_cfg)}
            mname = name.replace("Call(", "Call(").replace(",False)", ",False)")
            if mname not in succ or succ[mname] != env.abstract():
                return {"diverged_at_run": k, "trace": trace, "model": succ.get(mname), "impl": env.abstract()}
    return {"diverged_at_run": None, "runs": runs}
