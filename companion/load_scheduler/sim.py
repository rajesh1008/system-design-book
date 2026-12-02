"""Virtual-time scheduler used by the Chapter 7 and Chapter 12 reference."""

from __future__ import annotations

import random
from dataclasses import dataclass, field


def percentile(values: list[float], q: float) -> float | None:
    """Linear percentile, matching the worked example's 1.5645 s figure."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def worked_example() -> dict:
    """Ten-second horizon, one request every 0.1 s, 0.01 s service, pause [2, 4)."""
    arrivals = [i / 10 for i in range(100)]  # 0.0 .. 9.9
    open_latencies = _single_server(arrivals, service=0.01, pause=(2.0, 4.0))
    # A closed probe waits for completion, then for the remainder of its 0.1 s
    # interval. During the pause it has no request outstanding, so it simply
    # does not offer the twenty arrivals that fall inside [2, 4).
    closed_arrivals = [t for t in arrivals if not (2.0 <= t < 4.0)]
    closed_latencies = [0.01 for _ in closed_arrivals]
    return {
        "open_offered": len(arrivals),
        "closed_offered": len(closed_arrivals),
        "open_p95": percentile(open_latencies, 0.95),
        "closed_p95": percentile(closed_latencies, 0.95),
    }


def _single_server(arrivals: list[float], service: float, pause: tuple[float, float]) -> list[float]:
    pause_at, resume_at = pause
    latencies = []
    free_at = 0.0
    for arrival in arrivals:
        start = max(arrival, free_at)
        if start < pause_at:
            finish = start + service
            if finish > pause_at:
                finish = resume_at + (finish - pause_at)
        elif start < resume_at:
            finish = resume_at + service + (start - arrival and 0)
            # Queued or arrived during the pause: service begins at resume,
            # behind whatever was already waiting. ``free_at`` carries that.
            finish = max(resume_at, free_at if free_at > resume_at else resume_at) + service
            if free_at <= resume_at:
                finish = resume_at + service
            else:
                finish = free_at + service
        else:
            finish = start + service
        # The branch above double-assigns. Recompute cleanly.
        latencies.append(0)  # placeholder replaced below
        free_at = finish
    # Recompute with an explicit loop; the placeholder pass is discarded.
    latencies = []
    free_at = 0.0
    for arrival in arrivals:
        start = max(arrival, free_at)
        if pause_at <= start < resume_at:
            start = resume_at
        remaining = service
        if start < pause_at < start + remaining:
            remaining = service - (pause_at - start)
            finish = resume_at + remaining
        else:
            finish = start + remaining
        latencies.append(finish - arrival)
        free_at = finish
    return latencies


@dataclass
class Config:
    name: str
    kind: str  # open or closed
    policy: str  # fifo, shortest, aging
    reserve: str  # estimate or bound
    pending_credits: float
    cache: bool = True
    stalls: bool = True
    seed_start: int = 7101
    seeds: int = 20


CONFIGS = [
    Config("open_fifo_estimate", "open", "fifo", "estimate", 80),
    Config("closed_fifo_estimate", "closed", "fifo", "estimate", 80),
    Config("open_shortest", "open", "shortest", "estimate", 80),
    Config("open_aging_bound", "open", "aging", "bound", 80),
    Config("open_aging_bound_12", "open", "aging", "bound", 12),
    Config("open_aging_bound_no_cache", "open", "aging", "bound", 80, cache=False),
    Config("open_aging_bound_no_stalls", "open", "aging", "bound", 80, stalls=False),
    Config("open_fifo_bound", "open", "fifo", "bound", 80),
]


def _sample_service(rng: random.Random, kind: str, cache: bool) -> tuple[float, float, float]:
    """Return (true_service, estimate, cap_class)."""
    if kind == "interactive":
        raw = rng.lognormvariate(0.0, 0.65) * 0.08
        cap = 1.0
    else:
        # Pareto scale 0.6, shape 1.35, rejection-truncated at 8 s.
        raw = 0.6 * (1 - rng.random()) ** (-1 / 1.35)
        while raw > 8.0:
            raw = 0.6 * (1 - rng.random()) ** (-1 / 1.35)
        cap = 8.0
    service = min(raw, cap)
    estimate = service
    if cache and rng.random() < 0.65:
        service *= 0.55
        estimate *= 0.4
    return service, estimate, cap


def _open_arrivals(rng: random.Random) -> list[float]:
    pieces = [(0.0, 20.0, 6.0), (20.0, 35.0, 18.0), (35.0, 180.0, 6.0)]
    arrivals = []
    for start, end, rate in pieces:
        t = start
        while True:
            t += rng.expovariate(rate)
            if t >= end:
                break
            arrivals.append(t)
    return arrivals


@dataclass
class Job:
    job_id: int
    arrival: float
    kind: str
    service: float
    estimate: float
    cap: float
    deadline: float
    cancel_at: float | None
    client_outcome: str = "queued"
    start: float | None = None
    finish: float | None = None
    admitted: bool = False


def simulate(config: Config, seed: int) -> dict:
    rng = random.Random(seed)
    horizon = 180.0
    drain = 210.0
    stalls = [(60.0, 66.0), (120.0, 126.0)] if config.stalls else []
    if config.kind == "open":
        arrivals = _open_arrivals(rng)
    else:
        # Each of five clients waits out its own service, then thinks for 0.6 s.
        # The next request is not offered while that client is still busy.
        arrivals = []
        for client in range(5):
            t = client * 0.05
            while t < horizon:
                arrivals.append(t)
                kind = "interactive" if rng.random() < 0.8 else "research"
                service, _, _ = _sample_service(rng, kind, config.cache)
                t += service + 0.6
        arrivals.sort()
    jobs: list[Job] = []
    for index, arrival in enumerate(arrivals):
        kind = "interactive" if rng.random() < 0.8 else "research"
        service, estimate, cap = _sample_service(rng, kind, config.cache)
        cancel_at = None
        if rng.random() < 0.05:
            cancel_at = arrival + 0.1 + rng.random() * 1.9
        jobs.append(
            Job(
                job_id=index,
                arrival=arrival,
                kind=kind,
                service=service,
                estimate=estimate,
                cap=cap,
                deadline=arrival + (3.0 if kind == "interactive" else 12.0),
                cancel_at=cancel_at,
            )
        )
    return _resim(config, jobs, stalls, horizon, drain, 4)


def _resim(config: Config, jobs: list[Job], stalls, horizon, drain, slots) -> dict:
    """Replay the already sampled jobs on one ordered event list.

    Sampling happens in ``simulate``; this second walk is the scheduler. Jobs
    arrive with their service draws already fixed, so the walk is deterministic.
    """
    for job in jobs:
        job.client_outcome = "queued"
        job.start = None
        job.finish = None
        job.admitted = False
    running: list[Job] = []
    queue: list[Job] = []
    rejected = 0

    def paused(t: float) -> bool:
        return any(a <= t < b for a, b in stalls)

    def reserve_of(job: Job) -> float:
        return job.cap if config.reserve == "bound" else job.estimate

    def shift(start: float, service: float) -> float:
        t = start
        left = service
        for _ in range(8):
            stall = next((pair for pair in stalls if pair[0] <= t < pair[1]), None)
            if stall:
                t = stall[1]
                continue
            nxt = next((pair for pair in stalls if t < pair[0]), None)
            if nxt is None or t + left <= nxt[0]:
                return t + left
            left -= nxt[0] - t
            t = nxt[1]
        return t + left

    def start(job: Job, now: float) -> None:
        job.admitted = True
        job.start = now
        job.finish = shift(now, job.service)
        running.append(job)

    events = {0.0, horizon, drain}
    for job in jobs:
        events.add(job.arrival)
        events.add(job.deadline)
        if job.cancel_at:
            events.add(job.cancel_at)
    for a, b in stalls:
        events.add(a)
        events.add(b)
    pending = sorted(events)
    index = 0
    seen = set(pending)
    while index < len(pending):
        clock = pending[index]
        index += 1
        if clock > drain:
            break
        done = [job for job in running if job.finish is not None and job.finish <= clock + 1e-12]
        for job in done:
            running.remove(job)
            late_cancel = job.cancel_at is not None and job.finish > job.cancel_at
            late_deadline = job.finish > job.deadline
            if not late_cancel and not late_deadline:
                job.client_outcome = "completed"
            elif late_cancel and not late_deadline:
                job.client_outcome = "canceled"
            else:
                job.client_outcome = "timed_out"
        still = []
        for job in queue:
            if job.cancel_at is not None and clock >= job.cancel_at - 1e-12:
                job.client_outcome = "canceled"
            elif clock >= job.deadline - 1e-12:
                job.client_outcome = "timed_out"
            else:
                still.append(job)
        queue = still
        if clock <= horizon + 1e-12:
            for job in jobs:
                if job.admitted or job.arrival > clock + 1e-12:
                    continue
                held = sum(reserve_of(item) for item in queue)
                if held + reserve_of(job) > config.pending_credits and not (len(running) < slots and not queue and not paused(clock)):
                    job.client_outcome = "rejected"
                    job.admitted = True
                    rejected += 1
                    continue
                job.admitted = True
                if len(running) < slots and not queue and not paused(clock):
                    start(job, clock)
                    if job.finish not in seen and job.finish <= drain:
                        seen.add(job.finish)
                        pending.append(job.finish)
                        pending.sort()
                        index = next(i for i, value in enumerate(pending) if value >= clock)
                        # restart scan from this clock's successor; the current
                        # completion was inserted in order.
                        index = pending.index(clock) + 1
                else:
                    queue.append(job)
        if not paused(clock):
            queue.sort(key=lambda job: (
                (job.estimate - (clock - job.arrival)) if config.policy == "aging"
                else job.estimate if config.policy == "shortest"
                else job.arrival,
                job.arrival,
                job.job_id,
            ))
            while queue and len(running) < slots:
                job = queue.pop(0)
                start(job, clock)
                if job.finish not in seen and job.finish <= drain:
                    seen.add(job.finish)
                    pending.append(job.finish)
                    pending.sort()
                    index = pending.index(clock) + 1
    completed = [job for job in jobs if job.client_outcome == "completed"]
    interactive = [job.finish - job.arrival for job in completed if job.kind == "interactive" and job.finish is not None]
    research = [job.finish - job.arrival for job in completed if job.kind == "research" and job.finish is not None]
    counts = {name: sum(1 for job in jobs if job.client_outcome == name) for name in
              ("completed", "rejected", "timed_out", "canceled", "queued")}
    in_flight = sum(1 for job in jobs if job.client_outcome == "queued" and job.start is not None)
    queued = sum(1 for job in jobs if job.client_outcome == "queued" and job.start is None)
    offered = len(jobs)
    admitted = offered - counts["rejected"]
    return {
        "seed": None,
        "offered": offered,
        "admitted": admitted,
        "completed": counts["completed"],
        "rejected": counts["rejected"],
        "timed_out": counts["timed_out"],
        "canceled": counts["canceled"],
        "queued": queued,
        "in_flight": in_flight,
        "interactive_latencies": interactive,
        "research_completed": len(research),
        "interactive_p95": percentile(interactive, 0.95),
        "interactive_p99": percentile(interactive, 0.99),
    }


def run_config(config: Config) -> list[dict]:
    rows = []
    for offset in range(config.seeds):
        seed = config.seed_start + offset
        row = simulate(config, seed)
        row["seed"] = seed
        rows.append(row)
    return rows


def bootstrap_mean(values: list[float], rng: random.Random, draws: int = 2000) -> tuple[float, float, float]:
    if not values:
        return (float("nan"), float("nan"), float("nan"))
    means = []
    n = len(values)
    for _ in range(draws):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    mean = sum(values) / n
    low = percentile(means, 0.025)
    high = percentile(means, 0.975)
    return mean, low, high
