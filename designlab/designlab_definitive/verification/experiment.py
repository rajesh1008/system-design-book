"""Chapter 24 lab: run every check and print the results recorded in the chapter."""
from verification import model, pbt
F = dict(idempotent=True, check_at_exec=True, reconcile_first=True)

def main():
    print("== Explicit-state checker (safety), 2 workers, bounds 1/1/1")
    for name, cfg in (("Fixed", model.FIXED), ("NoIdempotency", model.FIXED._replace(idempotent=False)),
                      ("NoRecheck", model.FIXED._replace(check_at_exec=False)),
                      ("NoReconcile", model.FIXED._replace(reconcile_first=False))):
        n, v = model.check(cfg); print(f"{name:14s} states={n:5d}", "holds" if v is None else f"{v[0]} violated: {' -> '.join(x[0] if isinstance(x, tuple) else x for x in v[1])}")
    print("deadlocks (Fixed):", len(model.deadlocks(model.FIXED)))
    print("== State-space growth (Fixed design): workers, bound -> distinct states")
    for w in (1, 2, 3, 4):
        print(w, [model.check(model.Config(w, b, b, b, True, True, True))[0] for b in (1, 2, 3)])
    print("== Property-based testing, 5000 random schedules of 40 steps, seed 24")
    cases = {"Fixed": F, "NoIdempotency": {**F, "idempotent": False}, "NoRecheck": {**F, "check_at_exec": False},
             "NoReconcile": {**F, "reconcile_first": False}, "PolicyBeforeReplay": {**F, "policy_before_replay": True}}
    for n, f in cases.items():
        r = pbt.pbt(f)
        print(f"{n:18s}", "no failure in 5000" if r["failed_at_run"] is None else
              f"run {r['failed_at_run']}: {r['failure'][1]}; shrunk to {len(r['shrunk'])} steps: {' -> '.join(r['shrunk'])}")
    print("== Model-based testing, 2000 lockstep runs, seed 7")
    for n, f in cases.items():
        cfg = model.FIXED._replace(idempotent=f["idempotent"], check_at_exec=f["check_at_exec"], reconcile_first=f["reconcile_first"])
        r = pbt.mbt(f, cfg)
        print(f"{n:18s}", "conforms" if r["diverged_at_run"] is None else f"diverges at run {r['diverged_at_run']} after {' -> '.join(r['trace'])}")

    print("== Fraction of random schedules exposing each bug (5000 schedules, seed 24)")
    import random
    for n, f in cases.items():
        if n == "Fixed": continue
        rng = random.Random(24); k = sum(1 for _ in range(5000) if pbt.run(pbt.random_schedule(rng, f), **f)[1])
        print(f"{n:18s} {k} of 5000 ({k / 50:.2f} per cent)")
    print("== Exhaustive policy check (amounts -1.00 to 600.00 GBP in pence, 4 approval states)")
    from verification import policy
    for name, g in (("gateway_ok", policy.gateway_ok), ("gateway_buggy", policy.gateway_buggy)):
        bad, mono = policy.check(g); am = sorted({a for a, _ in bad})
        print(f"{name:14s} mismatches={len(bad)}", f"in {am[0]}..{am[-1]} pence" if am else "", f"monotonicity breaks={len(mono)}")

if __name__ == "__main__": main()
