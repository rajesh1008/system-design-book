"""Step 17: tenant isolation and budget enforcement, measured with real threads and a fair scheduler.

1. Budgets under concurrency. 32 threads run agent steps for one tenant whose budget is $100. Each step
   checks the budget, calls a model (a 20-50 ms sleep stands in for the call), then is charged its actual
   cost. Three designs: check-then-charge (the usual first version), reservation (reserve the step's
   maximum cost atomically before the call, settle the actual cost after), and hierarchical reservation
   (org > team > run, all reserved atomically in one critical section). Overspend is measured, not modelled.
2. Noisy neighbour. One shared pool of 8 model slots serves 10 tenants; tenant 0 bursts 20 times its
   normal rate for a minute. FIFO against deficit round robin (DRR) per tenant, in virtual time.
3. Key isolation. A response cache and a memory store keyed without the tenant leak across tenants; keyed
   with it they do not. Counted over 20,000 requests with overlapping prompts.
Rates, prices and sizes are STATED ASSUMPTIONS.
"""
import collections, hashlib, heapq, random, threading, time

class CheckThenCharge:
    def __init__(self, budget): self.left = budget; self.lock = threading.Lock(); self.spent = 0.0
    def run_step(self, max_cost, actual, call):
        with self.lock:
            if self.left < max_cost: return False
        call()                                                  # time of check != time of use
        with self.lock: self.left -= actual; self.spent += actual
        return True

class Reservation:
    def __init__(self, budget): self.left = budget; self.lock = threading.Lock(); self.spent = 0.0
    def run_step(self, max_cost, actual, call):
        with self.lock:
            if self.left < max_cost: return False
            self.left -= max_cost                               # reserve the worst case before calling
        call()
        with self.lock: self.left += max_cost - actual; self.spent += actual   # settle
        return True

class Hierarchical:
    """org > team > run budgets; a step reserves at every level in one critical section, or not at all."""
    def __init__(self, org, team, run): self.left = {"org": org, "team": team, "run": run}; self.lock = threading.Lock(); self.spent = 0.0
    def run_step(self, max_cost, actual, call):
        with self.lock:
            if min(self.left.values()) < max_cost: return False
            for k in self.left: self.left[k] -= max_cost
        call()
        with self.lock:
            for k in self.left: self.left[k] += max_cost - actual
            self.spent += actual
        return True

def budget_race(design, budget=100.0, threads=32, steps_per_thread=60, seed=17):
    rng = random.Random(seed); plan = [[(0.50, round(rng.uniform(0.10, 0.50), 3), rng.uniform(0.02, 0.05)) for _ in range(steps_per_thread)] for _ in range(threads)]
    acct = {"check-then-charge": lambda: CheckThenCharge(budget), "reservation": lambda: Reservation(budget),
            "hierarchical": lambda: Hierarchical(org=1000.0, team=budget, run=budget)}[design]()
    def worker(steps):
        for mx, actual, lat in steps:
            if not acct.run_step(mx, actual, lambda: time.sleep(lat)): break
    ts = [threading.Thread(target=worker, args=(p,)) for p in plan]
    for t in ts: t.start()
    for t in ts: t.join()
    return {"design": design, "budget": budget, "spent": round(acct.spent, 2), "overspend": round(max(0.0, acct.spent - budget), 2),
            "unused_at_end": round(max(0.0, budget - acct.spent), 2)}

def noisy_neighbour(policy, tenants=10, slots=8, seconds=600, seed=171, burst=True):
    """Virtual time. Each tenant sends 0.15 req/s (Poisson); tenant 0 sends 20 times that (3 req/s) between
    t=200 and t=260. Service time 2-6 s (uniform), so the pool runs at 75% utilization outside the burst and
    is overloaded during it. Returns p95 wait for quiet tenants and for tenant 0."""
    rng = random.Random(seed); arrivals = []
    for t_id in range(tenants):
        t = 0.0
        while t < seconds:
            rate = 3.0 if (burst and t_id == 0 and 200 <= t < 260) else 0.15
            t += rng.expovariate(rate); arrivals.append((t, t_id, rng.uniform(2, 6)))
    arrivals.sort()
    free = [0.0] * slots; heapq.heapify(free)
    queues = collections.defaultdict(collections.deque); fifo = collections.deque()
    deficit = collections.defaultdict(float); order = list(range(tenants)); rr = 0; QUANTUM = 4.0
    waits = collections.defaultdict(list); i = 0; now = 0.0
    def pick():
        nonlocal rr
        if policy == "fifo": return fifo.popleft() if fifo else None
        while any(queues.values()):
            t_id = order[rr % tenants]
            if queues[t_id]:
                if deficit[t_id] >= queues[t_id][0][2]:
                    item = queues[t_id].popleft(); deficit[t_id] -= item[2]; return item
                deficit[t_id] += QUANTUM; rr += 1
            else:
                deficit[t_id] = 0.0; rr += 1
        return None
    while i < len(arrivals) or fifo or any(queues.values()):
        slot_free = heapq.heappop(free); now = max(now, slot_free)
        while i < len(arrivals) and arrivals[i][0] <= now:
            (fifo.append if policy == "fifo" else queues[arrivals[i][1]].append)(arrivals[i]); i += 1
        item = pick()
        if item is None:
            if i < len(arrivals): heapq.heappush(free, arrivals[i][0]); continue
            break
        waits[item[1]].append(now - item[0]); heapq.heappush(free, now + item[2])
    q = lambda xs: sorted(xs)[int(.95 * len(xs))] if xs else 0.0
    quiet = [w for t_id, ws in waits.items() if t_id != 0 for w in ws]
    return {"policy": policy + ("" if burst else ", no burst"), "quiet_tenants_p95_wait_s": round(q(quiet), 1), "noisy_tenant_p95_wait_s": round(q(waits[0]), 1),
            "requests": sum(len(v) for v in waits.values())}

def key_isolation(requests=20000, tenants=50, seed=172):
    rng = random.Random(seed); prompts = [f"What is the refund policy for fare class {c}?" for c in "ABCDEFGHIJ"]
    out = {}
    for design in ("key without tenant", "key with tenant"):
        cache = {}; leaks = 0; hits = 0
        for _ in range(requests):
            t = rng.randrange(tenants); p = rng.choice(prompts)
            k = hashlib.sha256(((f"{t}\x00" if design == "key with tenant" else "") + p).encode()).hexdigest()
            if k in cache:
                hits += 1; leaks += cache[k] != t            # answer was produced for (and may contain data of) another tenant
            else:
                cache[k] = t
        out[design] = {"hits": hits, "cross_tenant_hits": leaks}
    return out

def report():
    return {"budget_race": [budget_race(d) for d in ("check-then-charge", "reservation", "hierarchical")],
            "noisy_neighbour": [noisy_neighbour("fifo", burst=False)] + [noisy_neighbour(p) for p in ("fifo", "drr")], "key_isolation": key_isolation()}
