"""Automated failure clustering: normalize error text, featurize, cluster, score against planted causes."""
import re
from collections import Counter
from math import comb

def normalize(msg):
    msg = msg.lower()
    msg = re.sub(r"\b\d+[a-z]?\b", "<n>", msg)          # numbers, seat ids
    msg = re.sub(r"\b(eur|gbp|cad|usd)\b", "<cur>", msg)
    return msg

def features(traj):
    toks = set(re.findall(r"[a-z<>_-]+", normalize(traj["error"])))
    toks.add("last_tool=" + traj["steps"][-1])
    return toks

def jaccard(a, b):
    return len(a & b) / len(a | b)

def cluster(trajs, threshold=0.3):
    """Single-link agglomerative clustering with union-find on Jaccard similarity >= threshold."""
    feats = [features(t) for t in trajs]; parent = list(range(len(trajs)))
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for i in range(len(feats)):
        for j in range(i + 1, len(feats)):
            if jaccard(feats[i], feats[j]) >= threshold:
                parent[find(i)] = find(j)
    return [find(i) for i in range(len(trajs))]

def exact_text_groups(trajs):
    ids = {}; return [ids.setdefault(t["error"], len(ids)) for t in trajs]

def adjusted_rand(labels_true, labels_pred):
    n = len(labels_true); cont = Counter(zip(labels_true, labels_pred))
    a = Counter(labels_true); b = Counter(labels_pred)
    s_ij = sum(comb(v, 2) for v in cont.values()); s_a = sum(comb(v, 2) for v in a.values()); s_b = sum(comb(v, 2) for v in b.values())
    exp = s_a * s_b / comb(n, 2); mx = (s_a + s_b) / 2
    return (s_ij - exp) / (mx - exp) if mx != exp else 1.0

def report(trajs, threshold=0.3):
    fails = [t for t in trajs if not t["ok"]]; truth = [t["cause"] for t in fails]
    pred = cluster(fails, threshold); naive = exact_text_groups(fails)
    return {"failures": len(fails), "true_causes": len(set(truth)),
            "clusters": len(set(pred)), "ari": round(adjusted_rand(truth, pred), 3),
            "exact_text_groups": len(set(naive)), "exact_text_ari": round(adjusted_rand(truth, naive), 3)}
