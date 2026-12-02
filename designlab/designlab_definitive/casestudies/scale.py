"""Case study 15: an agent platform serving one million users.

  estimates()   - request rate, tokens and GPU count from STATED ASSUMPTIONS, with and without prefix caching;
  day(policy)   - a minute-by-minute fluid simulation of one day: diurnal load, a 3x spike for 20 minutes,
                  capacity that autoscales toward 70% utilization with a 6-minute provisioning lag.
                  Policies: 'fifo' (one queue for everything) and 'admission' (interactive first, batch
                  deferred, per-tenant token buckets cap any tenant at 5% of capacity).
Interactive requests meet the SLO if their queueing delay is at most 2 seconds.
"""
import math

ASSUME = {"registered": 1_000_000, "dau_share": 0.25, "requests_per_dau": 24, "interactive_share": 0.7, "peak_factor": 3.0,
          "prompt_tokens": 6_000, "output_tokens": 500, "steps_per_request": 4,
          "gpu_prefill_tps": 20_000, "gpu_decode_tps": 2_500, "prefix_cache_hit": 0.6, "usd_per_gpu_hour": 2.5}

def estimates(a=ASSUME):
    dau = a["registered"] * a["dau_share"]; req = dau * a["requests_per_dau"]
    avg_rps = req / 86400; peak_rps = avg_rps * a["peak_factor"]; calls = peak_rps * a["steps_per_request"]
    def gpus(hit):
        prefill = calls * a["prompt_tokens"] * (1 - hit) / a["gpu_prefill_tps"]
        decode = calls * a["output_tokens"] / a["gpu_decode_tps"]
        return math.ceil(prefill + decode)
    g0, g1 = gpus(0.0), gpus(a["prefix_cache_hit"])
    return {"dau": int(dau), "requests_per_day": int(req), "avg_rps": round(avg_rps, 1), "peak_rps": round(peak_rps, 1),
            "peak_model_calls_per_s": round(calls, 1), "gpus_at_peak_no_cache": g0, "gpus_at_peak_with_prefix_cache": g1,
            "usd_per_day_if_peak_all_day_no_cache": round(g0 * 24 * a["usd_per_gpu_hour"]),
            "usd_per_day_if_peak_all_day_with_cache": round(g1 * 24 * a["usd_per_gpu_hour"])}

def load(minute, base_rpm):
    diurnal = 1 + 0.8 * math.sin(2 * math.pi * (minute - 8 * 60) / 1440)           # peak mid-afternoon
    spike = 3.0 if 14 * 60 <= minute < 14 * 60 + 20 else 1.0
    return base_rpm * diurnal * spike

def day(policy="fifo", base_rpm=ASSUME["registered"] * ASSUME["dau_share"] * ASSUME["requests_per_dau"] / 1440, inter_share=0.7, slo_s=2.0, lag_min=6, target=0.7, per_req_capacity_s=1.0, trace=None):
    """Capacity in requests per minute = servers * 60 / per_req_capacity_s (a server is one request-second per second).
    Fluid queues per class. Throttled requests from the capped tenant count as SLO misses."""
    servers = math.ceil(load(0, base_rpm) / 60 * per_req_capacity_s / target); pending = []
    qi = qb = 0.0; met = total_i = 0.0; shed_b = served_b = 0.0; deferred_peak = 0.0; server_min = 0
    for m in range(1440):
        lam = load(m, base_rpm); li, lb = lam * inter_share, lam * (1 - inter_share)
        cap = servers * 60 / per_req_capacity_s
        if policy == "fifo":
            q = qi + qb + li + lb; served = min(q, cap); wait_s = max(0.0, (q - cap)) / cap * 60
            frac_i = (qi + li) / q if q else 0; qi = (q - served) * frac_i; qb = (q - served) * (1 - frac_i)
            if wait_s <= slo_s: met += li
            total_i += li
        else:
            # token bucket: the largest tenant is 20% of interactive traffic during the spike, capped at 5% of capacity
            heavy = li * (0.2 if 14 * 60 <= m < 14 * 60 + 20 else 0.05); limit = 0.05 * cap
            throttled = max(0.0, heavy - limit); li_adm = li - throttled
            qi_tot = qi + li_adm; si = min(qi_tot, cap); wait_s = max(0.0, qi_tot - cap) / cap * 60; qi = qi_tot - si
            if wait_s <= slo_s: met += li_adm
            total_i += li
            room = cap - si; qb += lb; sb = min(qb, room); qb -= sb; served_b += sb; deferred_peak = max(deferred_peak, qb)
            shed_b += throttled
        # autoscaler: desired servers from observed demand, applied after the provisioning lag
        demand = (li + lb) / 60 * per_req_capacity_s
        pending.append((m + lag_min, math.ceil(demand / target)))
        while pending and pending[0][0] <= m: servers = max(1, pending.pop(0)[1])
        server_min += servers
        if trace is not None: trace.append((m, lam, cap, qi, qb))
    return {"policy": policy, "interactive_within_slo": round(met / total_i, 4),
            "admitted_interactive_within_slo": round(met / (total_i - shed_b), 4), "server_hours": round(server_min / 60),
            "tenant_requests_throttled": int(shed_b), "batch_backlog_peak": int(deferred_peak), "batch_left_at_midnight": int(qb)}

def lag_sensitivity(lags=(2, 6, 12)):
    return {f"lag={l}min": {p: day(p, lag_min=l)["interactive_within_slo"] for p in ("fifo", "admission")} for l in lags}
