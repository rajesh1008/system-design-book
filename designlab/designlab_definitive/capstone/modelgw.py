"""Step 8: the model gateway, with routing, a circuit breaker, a retry budget, deadlines and fallback.

The gateway logic (Router, CircuitBreaker, RetryBudget) is ordinary code that runs on a clock it is given,
so the same classes can serve live traffic or, as here, an hour of synthetic traffic in virtual time.
Providers (all STATED ASSUMPTIONS, not measurements of any vendor):
  A  primary large model   $1 / $4 per million input / output tokens, median 0.8 s, context 200k, tools
  B  fallback large model  $3 / $15, median 1.1 s, context 200k, tools
  C  small model           $0.15 / $0.60, median 0.3 s, context 16k, no tools; fit for classification
Traffic: 50 requests a second for one hour: 60% chat with tools (4k in, 400 out), 10% long context (90k in,
600 out), 30% classification (1k in, 10 out). Each request has a 10 s deadline.
Incidents on A: 10 minutes of outage (t=1200-1800 s; requests hang until the attempt times out) and
5 minutes of brownout (t=2400-2700 s; latency x5).
Billing assumption: a call that hangs in an outage is not billed; a call cut off by a timeout is billed
for its input tokens.
Designs compared: direct to A (one attempt, 10 s timeout); direct with up to 3 attempts (3 s timeout each,
exponential backoff); the gateway (routing by class, breaker, retry budget 10%, 4 s timeout on A, fallback).
"""
import heapq, math, random

PROV = {"A": {"in": 1.0, "out": 4.0, "p50": 0.8, "ctx": 200_000, "tools": True},
        "B": {"in": 3.0, "out": 15.0, "p50": 1.1, "ctx": 200_000, "tools": True},
        "C": {"in": 0.15, "out": 0.60, "p50": 0.3, "ctx": 16_000, "tools": False}}
CLASSES = [("chat", 0.6, 4000, 400, True), ("long", 0.1, 90_000, 600, True), ("classify", 0.3, 1000, 10, False)]
DEADLINE = 10.0

def a_state(t):
    if 1200 <= t < 1800: return "outage"
    if 2400 <= t < 2700: return "brownout"
    return "ok"

class CircuitBreaker:
    """Closed -> open when the failure rate over the last `window` seconds exceeds `threshold` with at least
    `min_calls`; open -> half-open after `cooldown`; half-open lets one probe through; success closes it."""
    def __init__(self, window=20.0, threshold=0.5, min_calls=20, cooldown=30.0):
        self.w, self.th, self.min, self.cool = window, threshold, min_calls, cooldown
        self.events = []; self.state = "closed"; self.opened = 0.0; self.probe_out = False; self.transitions = []
    def available(self, now):
        """Peek: could a call go through now? (Does not consume the half-open probe.)"""
        if self.state == "open" and now - self.opened >= self.cool: self.state = "half-open"; self.transitions.append((round(now), "half-open"))
        return self.state == "closed" or (self.state == "half-open" and not self.probe_out)
    def acquire(self, now):
        """Called when the router actually sends to this provider."""
        if self.state == "half-open": self.probe_out = True
    def record(self, now, ok):
        if self.state == "half-open":
            self.probe_out = False
            if ok: self.state = "closed"; self.events = []; self.transitions.append((round(now), "closed"))
            else: self.state = "open"; self.opened = now; self.transitions.append((round(now), "open"))
            return
        self.events.append((now, ok)); self.events = [e for e in self.events if now - e[0] <= self.w]
        fails = sum(1 for _, o in self.events if not o)
        if self.state == "closed" and len(self.events) >= self.min and fails / len(self.events) > self.th:
            self.state = "open"; self.opened = now; self.transitions.append((round(now), "open"))

class RetryBudget:
    """Retries may add at most `ratio` of the first attempts seen in the last minute (as in gRPC and Envoy)."""
    def __init__(self, ratio=0.1): self.ratio = ratio; self.first = []; self.retries = []
    def first_attempt(self, now): self.first.append(now)
    def allow(self, now):
        self.first = [t for t in self.first if now - t < 60]; self.retries = [t for t in self.retries if now - t < 60]
        if len(self.retries) < self.ratio * max(1, len(self.first)): self.retries.append(now); return True
        return False

class Router:
    """Picks providers that can serve the request (context, tools), cheapest first, skipping open breakers."""
    def __init__(self, breakers): self.br = breakers
    def candidates(self, cls, tin, tools, now):
        ok = [p for p, s in PROV.items() if s["ctx"] >= tin and (s["tools"] or not tools)]
        if cls != "classify": ok = [p for p in ok if p != "C"]
        ok.sort(key=lambda p: PROV[p]["in"])
        return [p for p in ok if self.br[p].available(now)]

def attempt(p, t, rng, timeout):
    """Outcome of one call to provider p started at t: (ok, seconds)."""
    st = a_state(t) if p == "A" else "ok"
    if st == "outage": return False, timeout
    lat = PROV[p]["p50"] * math.exp(rng.gauss(0, 0.5)) * (5 if st == "brownout" else 1)
    if rng.random() < 0.002: return False, min(lat, timeout)      # background error rate
    return (lat <= timeout), min(lat, timeout)

def cost(p, tin, tout): return (tin * PROV[p]["in"] + tout * PROV[p]["out"]) / 1e6

def simulate(design, rps=50, seconds=3600, seed=8):
    rng = random.Random(seed); n = rps * seconds
    br = {p: CircuitBreaker() for p in PROV}; router = Router(br); budget = RetryBudget()
    pending = []                                   # (finish_time, provider, ok) -> breaker records in time order
    res = {"ok": 0, "lat": [], "cost": 0.0, "attempts": 0, "a_attempts_outage": 0, "req_outage": 0}
    for i in range(n):
        t = i / rps; r = rng.random(); acc = 0
        for cls, share, tin, tout, tools in CLASSES:
            acc += share
            if r < acc: break
        while pending and pending[0][0] <= t:
            ft, p, ok = heapq.heappop(pending); br[p].record(ft, ok)
        outage = a_state(t) == "outage"; res["req_outage"] += outage
        now = t; done = False
        if design == "direct" or design == "retries":
            tries = 1 if design == "direct" else 3
            per_try = 10.0 if design == "direct" else 3.0                     # retries need a shorter per-attempt timeout
            for k in range(tries):
                if now - t >= DEADLINE: break
                ok, d = attempt("A", now, rng, min(DEADLINE - (now - t), per_try)); res["attempts"] += 1; res["a_attempts_outage"] += a_state(now) == "outage"
                res["cost"] += cost("A", tin, tout) if ok else (0.0 if a_state(now) == "outage" else cost("A", tin, 0))
                now += d
                if ok: done = True; break
                now += 0.2 * (2 ** k)                                          # backoff
        else:
            budget.first_attempt(t); first = True
            while not done and DEADLINE - (now - t) > 0.5:
                cands = router.candidates(cls, tin, tools, now)
                if not cands: break
                if not first and not budget.allow(now): break
                p = cands[0]; br[p].acquire(now); timeout = min(4.0 if p == "A" else 8.0, DEADLINE - (now - t))
                ok, d = attempt(p, now, rng, timeout); res["attempts"] += 1; res["a_attempts_outage"] += (p == "A" and a_state(now) == "outage")
                res["cost"] += cost(p, tin, tout) if ok else (0.0 if (p == "A" and a_state(now) == "outage") else cost(p, tin, 0))
                heapq.heappush(pending, (now + d, p, ok)); now += d; first = False
                if ok: done = True
        if done and now - t <= DEADLINE: res["ok"] += 1; res["lat"].append(now - t)
    lat = sorted(res["lat"])
    return {"design": design, "requests": n, "success_rate": round(res["ok"] / n, 4),
            "p50_s": round(lat[len(lat) // 2], 2), "p95_s": round(lat[int(.95 * len(lat))], 2), "p99_s": round(lat[int(.99 * len(lat))], 2),
            "cost_per_1k_requests_usd": round(1000 * res["cost"] / n, 2), "attempts_per_request": round(res["attempts"] / n, 3),
            "attempts_on_A_per_request_during_outage": round(res["a_attempts_outage"] / max(1, res["req_outage"]), 2),
            "breaker_A_transitions": br["A"].transitions[:12] if design == "gateway" else None}

def report():
    return [simulate(d) for d in ("direct", "retries", "gateway")]
