"""Chapter 15 gap lab: context-window management, compression and memory consolidation.
Synthetic sessions; seeded; standard library only. Token counts are word counts (an approximation)."""
import random
from collections import defaultdict

FILLER = ("thanks", "ok let me check that", "could you also look at the earlier email", "sounds good",
          "I am not sure yet", "let us come back to this later", "that makes sense to me", "please continue")
SLOTS = ("budget", "deadline", "region", "owner", "vendor", "priority", "currency", "approver")

def session(rng, turns=120, facts=24, updates=8):
    """A long working session: facts are stated at random turns, some are later changed,
    and questions near the end need the latest value of a slot."""
    log = []; state = {}; stated = sorted(rng.sample(range(turns - 20), facts))
    upd = sorted(rng.sample([t for t in range(20, turns - 10) if t not in stated], updates))
    for t in range(turns):
        if t in stated or t in upd:
            slot = rng.choice(SLOTS) if t in stated else rng.choice(sorted(state) or list(SLOTS))
            val = f"{slot}-{rng.randint(100, 999)}"; state[slot] = val
            log.append({"t": t, "text": f"Note: the {slot} is now {val} for this project.", "slot": slot, "val": val})
        else:
            log.append({"t": t, "text": " ".join(rng.choice(FILLER) for _ in range(rng.randint(3, 9))), "slot": None, "val": None})
    return log, dict(state)

def ntok(text): return len(text.split())

def ctx_truncate(log, budget):
    out = []; used = 0
    for e in reversed(log):
        if used + ntok(e["text"]) > budget: break
        out.append(e); used += ntok(e["text"])
    return [e["text"] for e in reversed(out)], used

P_MISS = 0.05   # assumed share of fact-bearing turns the salience detector or slot extractor misses
def missed(e): return random.Random(e["t"] * 7919 + len(e["text"])).random() < P_MISS

def ctx_extractive(log, budget, recent=5):
    """Compress older turns by keeping only sentences that carry a slot value (salience rule), plus a recent window."""
    older = [e for e in log[:-recent] if e["slot"] and not missed(e)]; texts = [e["text"] for e in older] + [e["text"] for e in log[-recent:]]
    while sum(map(ntok, texts)) > budget and texts: texts.pop(0)
    return texts, sum(map(ntok, texts))

def ctx_state(log, budget, recent=5):
    """Structured state: one line per slot with the latest value (supersession), plus a recent window."""
    st = {}
    for e in log[:-recent]:
        if e["slot"] and not missed(e): st[e["slot"]] = e["val"]
    lines = [f"{k}: {v}" for k, v in sorted(st.items())]; win = [e["text"] for e in log[-recent:]]
    texts = lines + win
    while sum(map(ntok, texts)) > budget and len(texts) > len(lines): texts.pop(len(lines))
    return texts, sum(map(ntok, texts))

def answer(texts, slot):
    """Reader: the last value mentioned for the slot wins (a deterministic stand-in for a careful model)."""
    val = None
    for x in texts:
        if x.startswith(f"{slot}: "): val = x.split(": ", 1)[1]
        elif f"the {slot} is now " in x: val = x.split(f"the {slot} is now ", 1)[1].split()[0]
    return val

def compare(n=400, budgets=(150, 300, 600), seed=1515):
    out = {}
    for b in budgets:
        for name, f in (("truncate oldest", ctx_truncate), ("extractive compression", ctx_extractive), ("structured state + recent", ctx_state)):
            rng = random.Random(seed); ok = tot = used = 0
            for _ in range(n):
                log, state = session(rng); texts, u = f(log, b); used += u
                for slot, val in state.items(): tot += 1; ok += answer(texts, slot) == val
            out[f"budget {b}: {name}"] = {"accuracy_latest_value": round(ok / tot, 4), "mean_tokens": round(used / n, 1)}
    rng = random.Random(seed); full = [sum(ntok(e["text"]) for e in session(rng)[0]) for _ in range(50)]
    out["full session tokens (mean of 50)"] = round(sum(full) / len(full), 1)
    return out

# ---------- memory consolidation ----------
def consolidation(days=180, users=200, seed=1516, p_new=0.15, p_change=0.05, p_repeat=0.3):
    """Long-term memory per user. Naive store appends every extracted memory; retrieval returns the most similar,
    which for a slot is whichever copy happens to rank first (modelled as a random copy).
    Consolidated store keys memories by (user, slot), supersedes older values and deduplicates repeats."""
    rng = random.Random(seed); naive = defaultdict(list); cons = {}; truth = {}; stale = ok = tot = 0
    for d in range(days):
        for u in range(users):
            r = rng.random()
            if r < p_new + p_change:
                slot = rng.choice(SLOTS); val = f"{slot}-{rng.randint(100, 999)}"; truth[(u, slot)] = val
                naive[(u, slot)].append((d, val)); cons[(u, slot)] = (d, val)
            elif r < p_new + p_change + p_repeat and any(k[0] == u for k in [(u, s) for s in SLOTS if (u, s) in truth]):
                slot = rng.choice([s for s in SLOTS if (u, s) in truth]); naive[(u, slot)].append((d, truth[(u, slot)]))
        if d % 30 == 29:
            for (u, slot), v in truth.items():
                tot += 1; got = rng.choice(naive[(u, slot)])[1]; stale += got != v; ok += cons[(u, slot)][1] == v
    return {"naive_records": sum(len(v) for v in naive.values()), "consolidated_records": len(cons),
            "naive_stale_answer_rate": round(stale / tot, 4), "consolidated_stale_answer_rate": round(1 - ok / tot, 4)}

def experiment():
    return {"context_budgets": compare(), "memory_consolidation": consolidation()}
