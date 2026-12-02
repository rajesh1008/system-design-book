"""Case study 13: a sovereign, self-hosted agent platform. Every number in ASSUME is an assumption.
Standard library only; seeded."""
import hashlib, hmac, json, random

ASSUME = {"node_capex_usd": 300_000, "gpus_per_node": 8, "amortise_years": 4, "node_kw": 10.0, "usd_per_kwh": 0.12,
          "pue": 1.4, "colo_usd_per_node_month": 2_000, "ops_fte": 4, "usd_per_fte_year": 180_000,
          "prefill_tok_s_per_gpu": 20_000, "decode_tok_s_per_gpu": 2_500, "tokens_in_per_call": 6_000, "tokens_out_per_call": 500,
          "api_usd_per_m_in": 1.0, "api_usd_per_m_out": 4.0, "hours_per_month": 730}

def gpu_seconds_per_call(a=ASSUME):
    return a["tokens_in_per_call"] / a["prefill_tok_s_per_gpu"] + a["tokens_out_per_call"] / a["decode_tok_s_per_gpu"]

def tco(nodes=8, utilisations=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8), a=ASSUME):
    fixed = nodes * (a["node_capex_usd"] / (a["amortise_years"] * 12) + a["colo_usd_per_node_month"]
                     + a["node_kw"] * a["pue"] * a["hours_per_month"] * a["usd_per_kwh"]) + a["ops_fte"] * a["usd_per_fte_year"] / 12
    api_per_call = (a["tokens_in_per_call"] * a["api_usd_per_m_in"] + a["tokens_out_per_call"] * a["api_usd_per_m_out"]) / 1e6
    cap_calls = nodes * a["gpus_per_node"] * a["hours_per_month"] * 3600 / gpu_seconds_per_call(a)
    rows = {}
    for u in utilisations:
        calls = cap_calls * u
        rows[str(u)] = {"calls_per_month_m": round(calls / 1e6, 1), "self_hosted_usd_month": round(fixed),
                        "api_usd_month": round(calls * api_per_call), "self_usd_per_1k_calls": round(1000 * fixed / calls, 2),
                        "api_usd_per_1k_calls": round(1000 * api_per_call, 2)}
    return {"nodes": nodes, "fixed_usd_month": round(fixed), "capacity_calls_month_m": round(cap_calls / 1e6, 1),
            "break_even_utilisation": round(fixed / (cap_calls * api_per_call), 3), "by_utilisation": rows}

def break_even_sensitivity(scales=(1.0, 0.25, 0.1, 0.05), nodes=8, a=ASSUME):
    """Throughput per GPU depends on the model you can self-host and on batching; scale it down and the break-even moves."""
    out = {}
    for k in scales:
        b = dict(a, prefill_tok_s_per_gpu=a["prefill_tok_s_per_gpu"] * k, decode_tok_s_per_gpu=a["decode_tok_s_per_gpu"] * k)
        out[str(k)] = tco(nodes=nodes, utilisations=(0.5,), a=b)["break_even_utilisation"]
    return out

def availability(nodes_needed=6, spares=(0, 1, 2), years=20, seed=1313, node_mtbf_h=2_000, repair_h=(8, 72)):
    """Hours per year below the capacity needed at peak (09:00-18:00 weekdays), given node failures and repair time.
    repair_h: spare parts on site (8 h) versus parts shipped into a restricted site (72 h)."""
    out = {}
    for rep in repair_h:
        for s in spares:
            rng = random.Random(seed); n = nodes_needed + s; short = 0; hours = 0
            down_until = [0.0] * n
            for h in range(years * 8760):
                for i in range(n):
                    if down_until[i] <= h and rng.random() < 1 / node_mtbf_h: down_until[i] = h + rep
                dow, hod = (h // 24) % 7, h % 24
                if dow < 5 and 9 <= hod < 18:
                    hours += 1; short += sum(1 for d in down_until if d <= h) < nodes_needed
            out[f"repair {rep}h, N+{s}"] = round(short / years, 1)
    return out

# --- model artefact verification in a restricted network ---
KEY = b"offline-release-signing-key-held-in-hsm"   # stands in for an offline signing key; a real system uses asymmetric signatures

def manifest(files, version):
    m = {"version": version, "files": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(files.items())}}
    body = json.dumps(m, sort_keys=True).encode()
    return {"body": m, "sig": hmac.new(KEY, body, "sha256").hexdigest()}

def verify(level, files, man, installed_version):
    if level >= 1 and set(files) != set(man["body"]["files"]): return False
    if level >= 2 and any(hashlib.sha256(v).hexdigest() != man["body"]["files"][k] for k, v in files.items()): return False
    if level >= 3 and not hmac.compare_digest(hmac.new(KEY, json.dumps(man["body"], sort_keys=True).encode(), "sha256").hexdigest(), man["sig"]): return False
    if level >= 4 and man["body"]["version"] <= installed_version: return False
    return True

def artefact_attacks():
    good = {"model-00001.safetensors": b"weights-a" * 100, "model-00002.safetensors": b"weights-b" * 100, "tokenizer.json": b"{}"}
    old = {k: v + b"old" for k, v in good.items()}
    tampered = dict(good, **{"model-00002.safetensors": b"weights-evil" * 100})
    forged = manifest(tampered, 7); forged["sig"] = "0" * 64
    cases = {"genuine release v7": (good, manifest(good, 7), True),
             "tampered shard, original manifest": (tampered, manifest(good, 7), False),
             "tampered shard, rewritten unsigned manifest": (tampered, forged, False),
             "extra file smuggled in": (dict(good, **{"loader.py": b"import os"}), manifest(good, 7), False),
             "rollback to signed v5": (old, manifest(old, 5), False)}
    out = {}
    for lvl, name in ((1, "file list"), (2, "+ hashes"), (3, "+ signature"), (4, "+ version floor")):
        caught = sum(1 for f, m, ok in cases.values() if not ok and not verify(lvl, f, m, installed_version=6))
        accepted_genuine = verify(lvl, *cases["genuine release v7"][:2], installed_version=6)
        out[name] = {"attacks_caught_of_4": caught, "genuine_accepted": accepted_genuine}
    return out
