"""Case study 2: a personal assistant with long-term memory (an architectural analogue of consumer chat
assistants, not a description of any product).

Three measurements, all on synthetic data with STATED ASSUMPTIONS:
  estimates()      - daily tokens, cost and memory storage from stated usage assumptions;
  deletion()       - a user deletes a memory: how many derived copies survive, by design
                     (primary only; propagated by events; propagated + per-user key crypto-shredding);
  context_budget() - which remembered facts reach the model under a token budget, by selection policy.
"""
import math, random

ASSUME = {"dau": 2_000_000, "conversations_per_dau": 3, "turns_per_conversation": 6, "input_tokens_per_turn": 1_800,
          "output_tokens_per_turn": 350, "usd_per_m_input": 1.0, "usd_per_m_output": 4.0, "memories_per_user": 400,
          "bytes_per_memory": 2_048, "users_total": 10_000_000, "peak_factor": 3}

def estimates(a=ASSUME):
    turns = a["dau"] * a["conversations_per_dau"] * a["turns_per_conversation"]
    tin, tout = turns * a["input_tokens_per_turn"], turns * a["output_tokens_per_turn"]
    return {"turns_per_day": turns, "peak_turns_per_s": round(turns / 86400 * a["peak_factor"], 1),
            "input_tokens_per_day": tin, "output_tokens_per_day": tout,
            "model_usd_per_day": round(tin / 1e6 * a["usd_per_m_input"] + tout / 1e6 * a["usd_per_m_output"]),
            "usd_per_dau_per_month": round((tin / 1e6 * a["usd_per_m_input"] + tout / 1e6 * a["usd_per_m_output"]) * 30 / a["dau"], 3),
            "memory_storage_gb": round(a["users_total"] * a["memories_per_user"] * a["bytes_per_memory"] / 1e9, 1)}

# Derived stores holding a copy of each memory, with the delay (hours) before a propagated delete reaches them.
STORES = {"primary": 0.0, "vector_index": 0.05, "search_replica": 0.5, "summary_cache": 6.0, "analytics_lake": 24.0, "backups": 24 * 30}

def deletion(n=1000, seed=202, checkpoints=(1, 24, 24 * 30)):
    """Residual copies per deleted memory at each checkpoint (hours), for three designs."""
    rng = random.Random(seed); out = {}
    for design in ("primary_only", "propagated", "propagated_crypto_shred"):
        res = {h: 0 for h in checkpoints}
        for _ in range(n):
            for store, delay in STORES.items():
                if design == "primary_only":
                    gone_at = 0.0 if store == "primary" else (STORES["backups"] if store == "backups" else math.inf)   # backups still age out
                elif design == "propagated":
                    gone_at = delay * rng.uniform(0.5, 1.5) if store != "backups" else delay   # backups age out at retention
                else:
                    gone_at = 0.0 if store == "backups" else delay * rng.uniform(0.5, 1.5)   # key destroyed: backup copy unreadable
                for h in checkpoints:
                    if gone_at > h: res[h] += 1
        out[design] = {f"{h}h": round(res[h] / n, 2) for h in checkpoints}
    return out

def context_budget(n_cases=2000, seed=203, budget=1200):
    """Each case: 60 candidate memories (sizes 20-200 tokens), 4 of them needed for the turn. Relevance scores
    are noisy (needed items score higher on average). Some memories are near-duplicates of others."""
    rng = random.Random(seed); pol = {"recency": [0, 0], "relevance": [0, 0], "relevance_dedupe": [0, 0]}
    for _ in range(n_cases):
        items = []
        for i in range(60):
            need = i < 4
            items.append({"id": i, "need": need, "tokens": rng.randint(20, 200), "age": rng.random(),
                          "score": rng.gauss(0.7 if need else 0.4, 0.15), "group": i})
        for i in range(24):                                   # two near-duplicate copies of 12 plausible but unneeded items
            src = items[4 + i % 12]
            items.append({**src, "id": 100 + i, "score": src["score"] + 0.25, "need": False})
        def take(order, dedupe=False):
            used = 0; got = set(); seen = set()
            for it in order:
                if dedupe and it["group"] in seen: continue
                if used + it["tokens"] > budget: continue
                used += it["tokens"]; seen.add(it["group"])
                if it["need"]: got.add(it["id"])
            return len(got), used
        r = take(sorted(items, key=lambda x: x["age"]))
        pol["recency"][0] += r[0]; pol["recency"][1] += r[1]
        r = take(sorted(items, key=lambda x: -x["score"]))
        pol["relevance"][0] += r[0]; pol["relevance"][1] += r[1]
        r = take(sorted(items, key=lambda x: -x["score"]), dedupe=True)
        pol["relevance_dedupe"][0] += r[0]; pol["relevance_dedupe"][1] += r[1]
    return {k: {"needed_fact_recall": round(v[0] / (4 * n_cases), 3), "mean_tokens_used": round(v[1] / n_cases)} for k, v in pol.items()}
