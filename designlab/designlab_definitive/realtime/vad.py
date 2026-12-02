"""Energy-based voice activity detection on synthetic audio, and the endpointing trade-off.

Synthetic speech: bursts of noise at speech level separated by pauses, on a low noise floor.
Endpointing: the system decides the user finished after `silence_ms` of non-speech. A pause inside
an utterance longer than that cuts the user off (a false endpoint); every turn pays silence_ms of latency.
"""
import math, random

FRAME_MS = 20

def synth(rng, words=8, sr=8000, speech_amp=0.3, floor=0.01, pause_med_ms=250, pause_sigma=0.6):
    x, truth, pauses = [], [], []
    def seg(ms, amp, label):
        n = int(sr * ms / 1000)
        x.extend(rng.gauss(0, amp) for _ in range(n)); truth.extend([label] * n)
    seg(200, floor, 0)
    for w in range(words):
        seg(rng.uniform(150, 400), speech_amp, 1)
        if w < words - 1:
            p = pause_med_ms * math.exp(rng.gauss(0, pause_sigma)); pauses.append(p); seg(p, floor, 0)
    seg(1500, floor, 0)
    return x, truth, pauses

def vad(x, sr=8000, thresh_db=-30, hangover_frames=3):
    n = int(sr * FRAME_MS / 1000); out = []; hang = 0
    for i in range(0, len(x) - n + 1, n):
        e = sum(v * v for v in x[i:i + n]) / n
        db = 10 * math.log10(e + 1e-12)
        if db > thresh_db: hang = hangover_frames; out.append(1)
        elif hang > 0: hang -= 1; out.append(1)
        else: out.append(0)
    return out

def frame_accuracy(seed=31):
    rng = random.Random(seed); x, truth, _ = synth(rng); v = vad(x)
    n = int(8000 * FRAME_MS / 1000)
    t = [round(sum(truth[i * n:(i + 1) * n]) / n) for i in range(len(v))]
    return round(sum(a == b for a, b in zip(v, t)) / len(v), 3)

def endpoint_sweep(n_utt=5_000, seed=37, thresholds=(200, 300, 500, 700, 1000)):
    rng = random.Random(seed)
    utts = [[250 * math.exp(rng.gauss(0, 0.6)) for _ in range(7)] for _ in range(n_utt)]
    return {t: {"false_endpoint_share": round(sum(any(p > t for p in u) for u in utts) / n_utt, 3),
                "added_latency_ms": t} for t in thresholds}
