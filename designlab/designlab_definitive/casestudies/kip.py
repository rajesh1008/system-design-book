"""Case study 11: an enterprise knowledge intelligence platform. Permission-aware retrieval (no filter,
post-filter, pre-filter), index freshness (nightly batch against change data capture), and estimates.
Synthetic; seeded; standard library only. Every input is an assumption."""
import random

def estimates(docs=20_000_000, chunks_per_doc=12, dim=768, bytes_per=1, updates_per_day=150_000, queries_per_day=400_000):
    chunks = docs * chunks_per_doc
    return {"chunks": chunks, "vector_bytes_int8_GB": round(chunks * dim * bytes_per / 1e9), "updated_chunks_per_day": updates_per_day * chunks_per_doc,
            "queries_per_s_mean": round(queries_per_day / 86400, 1), "queries_per_s_peak_x4": round(4 * queries_per_day / 86400, 1)}

def acl_retrieval(seed=1101, docs=20000, groups=40, groups_per_user=3, queries=2000, k=10, relevant_per_query=8):
    """Each document belongs to one group. A query has relevant documents in several groups; the user may read
    only their groups. Scores: relevant documents rank above irrelevant ones with noise."""
    rng = random.Random(seed); out = {"no_filter": [0, 0, 0], "post_filter": [0, 0, 0], "pre_filter": [0, 0, 0]}   # leaked, permitted relevant found, permitted relevant total
    for _ in range(queries):
        user = set(rng.sample(range(groups), groups_per_user))
        rel = [(rng.randrange(groups), rng.random() + 1.0) for _ in range(relevant_per_query)]          # (group, score)
        noise = [(rng.randrange(groups), rng.random() * 1.6) for _ in range(300)]                      # candidates from the index
        cand = [(sc, g, True) for g, sc in rel] + [(sc, g, False) for g, sc in noise]
        cand.sort(reverse=True)
        allowed_rel = sum(g in user for g, _ in rel)
        top = cand[:k]
        out["no_filter"][0] += sum(g not in user for _, g, _ in top); out["no_filter"][1] += sum(r and g in user for _, g, r in top)
        post = [c for c in top if c[1] in user]
        out["post_filter"][1] += sum(r for _, _, r in post)
        pre = [c for c in cand if c[1] in user][:k]
        out["pre_filter"][1] += sum(r for _, _, r in pre)
        for m in out: out[m][2] += allowed_rel
    return {m: {"unauthorized_results_shown": v[0], "permitted_relevant_recall": round(v[1] / v[2], 3)} for m, v in out.items()}

def freshness(seed=1102, docs=50000, days=30, p_update_doc_day=0.01, queries_per_day=20000, cdc_lag_min=5):
    """A query is answered from a document; the answer is stale if the document changed after the version indexed.
    Nightly batch rebuilds the index at midnight; CDC indexes each change after a lag. Queries and updates are uniform in the day."""
    rng = random.Random(seed); stale = {"nightly": 0, "cdc": 0}; n = 0
    for d in range(days):
        upd = {}
        for _ in range(int(docs * p_update_doc_day)): upd.setdefault(rng.randrange(docs), []).append(rng.random() * 1440)
        hot = list(upd)
        for _ in range(queries_per_day):
            n += 1
            doc = rng.choice(hot) if rng.random() < 0.3 else rng.randrange(docs)   # 30% of queries hit recently changed docs (assumed)
            t = rng.random() * 1440
            ch = upd.get(doc, [])
            if any(c < t for c in ch): stale["nightly"] += 1   # changed today before the query: index is from midnight
            if any(c < t < c + cdc_lag_min for c in ch): stale["cdc"] += 1
    return {"queries": n, "stale_rate_nightly": round(stale["nightly"] / n, 4), "stale_rate_cdc_5min": round(stale["cdc"] / n, 5)}

def experiment():
    return {"estimates": estimates(), "acl_retrieval": acl_retrieval(), "freshness": freshness()}
