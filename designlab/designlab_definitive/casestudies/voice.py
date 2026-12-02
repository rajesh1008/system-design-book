"""Case study 5: a real-time voice agent platform. Latency budget by pipeline style, endpointing threshold against
cut-ins, and concurrency estimates. Synthetic; seeded; standard library only. Distributions are assumptions."""
import math, random

def latency(seed=501, n=20000):
    """Time from the end of the caller's speech to the first agent audio. Cascaded: endpoint wait + ASR final +
    model to first token + TTS to first audio, each lognormal. Streaming: ASR partials let the model start early,
    and TTS streams from the first sentence (overlap assumed to save 60% of the model stage)."""
    def ln(rng, med, s): return med * math.exp(rng.gauss(0, s))
    rng = random.Random(seed); cas, stm = [], []
    for _ in range(n):
        ep, asr, llm, tts = 500, ln(rng, 150, 0.4), ln(rng, 450, 0.5), ln(rng, 200, 0.4)
        cas.append(ep + asr + llm + tts); stm.append(ep + ln(rng, 60, 0.4) + 0.4 * ln(rng, 450, 0.5) + ln(rng, 120, 0.4))
    q = lambda v, p: sorted(v)[int(p * len(v))]
    return {"cascaded": {"p50_ms": round(q(cas, .5)), "p95_ms": round(q(cas, .95))}, "streaming": {"p50_ms": round(q(stm, .5)), "p95_ms": round(q(stm, .95))}}

def endpointing(seed=502, turns=20000, thresholds=(300, 500, 800), semantic_err=0.1, semantic_ms=50):
    """Within a turn, callers pause; pauses are exponential with mean 200 ms (assumed), 0-3 per turn. A silence-only
    endpointer ends the turn after `threshold` ms of silence, so a longer mid-turn pause is a cut-in. A semantic
    endpointer also asks a small classifier whether the words so far form a complete turn; it cuts in only when the
    pause exceeds 300 ms and the classifier is wrong (assumed 10%), and adds 50 ms."""
    out = {}
    for t in thresholds:
        rng = random.Random(seed); cut = 0
        for _ in range(turns):
            if any(rng.expovariate(1 / 200) > t for _ in range(rng.randint(0, 3))): cut += 1
        out[f"silence {t} ms"] = {"turns_cut_in": round(cut / turns, 4), "added_wait_ms": t}
    rng = random.Random(seed); cut = 0
    for _ in range(turns):
        if any(rng.expovariate(1 / 200) > 300 and rng.random() < semantic_err for _ in range(rng.randint(0, 3))): cut += 1
    out["silence 300 ms + semantic check"] = {"turns_cut_in": round(cut / turns, 4), "added_wait_ms": 300 + semantic_ms}
    return out

def estimates(calls_per_day=300_000, mean_min=4.0, peak_factor=3.0, streams_per_gpu=40):
    erl = calls_per_day * mean_min / (24 * 60); peak = erl * peak_factor
    return {"mean_concurrent_calls": round(erl), "peak_concurrent_calls": round(peak), "gpus_at_peak_plus_20pct": math.ceil(peak / streams_per_gpu * 1.2)}

def experiment():
    return {"estimates": estimates(), "latency": latency(), "endpointing": endpointing()}
