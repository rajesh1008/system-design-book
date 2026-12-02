"""Chapter 14 gap lab: GraphRAG against flat and iterative retrieval, entity resolution and master data,
and ontology (shape) validation, on a synthetic supply-chain corpus. Seeded, standard library only.
The corpus, alias rules and extraction-noise rates are assumptions stated in ASSUME."""
import random, re
from collections import defaultdict

ASSUME = {"suppliers": 40, "parts": 120, "products": 60, "plants": 15, "twin_share": 0.2,
          "p_alias": 0.6, "p_typo": 0.15, "extract_drop": 0.05, "extract_wrong": 0.03, "seed": 1414}
SUFFIX = ["Ltd", "Limited", "Inc", "Corporation", "Corp", "GmbH", "LLC"]
STEMS = ["Norfield", "Ashby", "Corran", "Delmont", "Eskdale", "Fenwick", "Garrow", "Halden", "Iverson", "Jarrow",
         "Kelso", "Lindale", "Morven", "Netherby", "Orrin", "Pelham", "Quarley", "Redmire", "Selby", "Tarrant"]
TRADES = ["Metals", "Plastics", "Circuits", "Castings", "Polymers", "Fasteners"]

def build(a=ASSUME):
    rng = random.Random(a["seed"]); names = set(); sup = []
    while len(sup) < a["suppliers"]:
        n = f"{rng.choice(STEMS)} {rng.choice(TRADES)}"
        if n not in names: names.add(n); sup.append(n)
    # near twins: distinct companies whose names differ by one letter (a real-world hazard for entity resolution)
    for i in range(int(a["twin_share"] * a["suppliers"])):
        base = sup[i]; t = base.replace(base.split()[0], base.split()[0][:-1] + "e", 1)
        if t not in names: names.add(t); sup.append(t)
    parts = [f"P-{i:03d}" for i in range(a["parts"])]; prods = [f"Model {chr(65 + i % 26)}{i:02d}" for i in range(a["products"])]
    plants = [f"Plant {c}" for c in ["Avon", "Brora", "Clyde", "Dee", "Esk", "Forth", "Garry", "Hull", "Irwell", "Jed", "Kent", "Lune", "Mersey", "Nith", "Ouse"][: a["plants"]]]
    T = set()
    for p in parts:
        for s in rng.sample(sup, rng.choice((1, 1, 2))): T.add((s, "SUPPLIES", p))
        for pr in rng.sample(prods, rng.choice((1, 2, 3))): T.add((p, "USED_IN", pr))
    for pr in prods: T.add((pr, "MADE_AT", rng.choice(plants)))
    return {"suppliers": sup, "parts": parts, "products": prods, "plants": plants, "triples": sorted(T)}

def alias(rng, name, a=ASSUME):
    if rng.random() > a["p_alias"]: return name
    v = name
    r = rng.random()
    if r < 0.4: v = f"{name} {rng.choice(SUFFIX)}"
    elif r < 0.7: v = name.upper()
    else: v = f"{name}, {rng.choice(SUFFIX)}."
    if rng.random() < a["p_typo"]:
        w = list(v); i = rng.randrange(1, len(w) - 1)
        if w[i].isalpha(): w[i] = "" if rng.random() < 0.5 else ("a" if w[i] != "a" else "e")
        v = "".join(w)
    return v

def corpus(kb, a=ASSUME):
    """One short document per fact; supplier names appear in varied surface forms."""
    rng = random.Random(a["seed"] + 1); docs = []
    tmpl = {"SUPPLIES": "{s} is an approved supplier of part {o}.", "USED_IN": "Part {s} is used in {o}.", "MADE_AT": "{s} is assembled at {o}."}
    for s, r, o in kb["triples"]:
        surf = alias(rng, s) if r == "SUPPLIES" else s
        docs.append({"id": len(docs), "text": tmpl[r].format(s=surf, o=o), "fact": (s, r, o), "surface": surf})
    return docs

def extract(docs, a=ASSUME):
    """Simulated extractor: parses each document, drops some facts and corrupts a few (assumed rates).
    Returns (triples, injected errors by kind, map doc id -> triple or None)."""
    rng = random.Random(a["seed"] + 2); out = []; wrong = defaultdict(list); per_doc = {}
    pat = [(re.compile(r"^(.*) is an approved supplier of part (P-\d+)\.$"), "SUPPLIES"),
           (re.compile(r"^Part (P-\d+) is used in (Model \w+)\.$"), "USED_IN"), (re.compile(r"^(Model \w+) is assembled at (Plant \w+)\.$"), "MADE_AT")]
    plants = sorted({d["fact"][2] for d in docs if d["fact"][1] == "MADE_AT"}); parts = sorted({d["fact"][0] for d in docs if d["fact"][1] == "USED_IN"})
    for d in docs:
        per_doc[d["id"]] = None
        for rx, rel in pat:
            m = rx.match(d["text"])
            if not m: continue
            if rng.random() < a["extract_drop"]: break
            s, o = m.group(1), m.group(2); t = (s, rel, o)
            u = rng.random()
            if u < a["extract_wrong"]:
                t = (o, rel, s); wrong["subject/object swapped"].append(t)
            elif u < 2 * a["extract_wrong"] and rel == "MADE_AT":
                extra = (s, rel, rng.choice([x for x in plants if x != o])); out.append(extra); wrong["extra plant asserted"].append(extra)
            elif u < 3 * a["extract_wrong"] and rel == "USED_IN":
                t = (rng.choice([x for x in parts if x != s]), rel, o); wrong["wrong part, right type"].append(t)
            out.append(t); per_doc[d["id"]] = t; break
    return out, wrong, per_doc

# ---------- entity resolution ----------
def norm(n):
    n = n.lower().replace(",", " ").replace(".", " ")
    toks = [t for t in n.split() if t not in {s.lower() for s in SUFFIX}]
    return " ".join(toks)

def jaro_winkler(s, t):
    if s == t: return 1.0
    ls, lt = len(s), len(t); md = max(ls, lt) // 2 - 1
    ms, mt = [False] * ls, [False] * lt; m = 0
    for i in range(ls):
        for j in range(max(0, i - md), min(lt, i + md + 1)):
            if not mt[j] and s[i] == t[j]: ms[i] = mt[j] = True; m += 1; break
    if not m: return 0.0
    k = tr = 0
    for i in range(ls):
        if ms[i]:
            while not mt[k]: k += 1
            tr += s[i] != t[k]; k += 1
    j = (m / ls + m / lt + (m - tr / 2) / m) / 3; p = 0
    for x, y in zip(s[:4], t[:4]):
        if x != y: break
        p += 1
    return j + p * 0.1 * (1 - j)

def resolve(surfaces, method, threshold=0.95, block=True):
    """Return a map surface -> cluster id. method: exact | normalised | fuzzy."""
    parent = {s: s for s in surfaces}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def union(x, y): parent[find(x)] = find(y)
    keyf = (lambda s: s) if method == "exact" else norm
    groups = defaultdict(list)
    for s in surfaces: groups[keyf(s)].append(s)
    for g in groups.values():
        for s in g[1:]: union(s, g[0])
    comparisons = 0
    if method == "fuzzy":
        keys = sorted(groups); blocks = defaultdict(list)
        for k in keys: blocks[k[:2] if block else ""].append(k)
        for b in blocks.values():
            for i in range(len(b)):
                for j in range(i + 1, len(b)):
                    comparisons += 1
                    if jaro_winkler(b[i], b[j]) >= threshold: union(groups[b[i]][0], groups[b[j]][0])
    return {s: find(s) for s in surfaces}, comparisons

def er_quality(docs, method, threshold=0.95, block=True):
    sup_docs = [d for d in docs if d["fact"][1] == "SUPPLIES"]
    truth = {d["surface"]: d["fact"][0] for d in sup_docs}
    truth.update({n: n for n in {d["fact"][0] for d in sup_docs}})   # the master list of supplier names is part of the input
    surf = sorted(truth); cl, comps = resolve(surf, method, threshold, block)
    tp = fp = fn = 0
    for i in range(len(surf)):
        for j in range(i + 1, len(surf)):
            same_t = truth[surf[i]] == truth[surf[j]]; same_p = cl[surf[i]] == cl[surf[j]]
            tp += same_t and same_p; fp += same_p and not same_t; fn += same_t and not same_p
    prec = tp / (tp + fp) if tp + fp else 1.0; rec = tp / (tp + fn) if tp + fn else 1.0
    return {"surface_forms": len(surf), "clusters": len(set(cl.values())), "true_entities": len(set(truth.values())),
            "pair_precision": round(prec, 4), "pair_recall": round(rec, 4), "f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
            "comparisons": comps}, cl

# ---------- retrieval and question answering ----------
def gold_impact(kb, supplier):
    T = kb["triples"]; parts = {o for s, r, o in T if r == "SUPPLIES" and s == supplier}
    prods = {o for s, r, o in T if r == "USED_IN" and s in parts}
    return {o for s, r, o in T if r == "MADE_AT" and s in prods}

def toks(x): return set(re.findall(r"[a-z0-9\-]+", x.lower()))

def lexical(docs, query, k):
    q = toks(query); sc = sorted(((len(q & toks(d["text"])), -d["id"], d) for d in docs), key=lambda t: (t[0], t[1]), reverse=True)
    return [d for s, _, d in sc[:k] if s > 0]

def answer_from_facts(facts, supplier_forms):
    parts = {o for s, r, o in facts if r == "SUPPLIES" and s in supplier_forms}
    prods = {o for s, r, o in facts if r == "USED_IN" and s in parts}
    return {o for s, r, o in facts if r == "MADE_AT" and s in prods}

def f1(pred, gold):
    if not pred and not gold: return 1.0
    tp = len(pred & gold); p = tp / len(pred) if pred else 0.0; r = tp / len(gold) if gold else 0.0
    return 2 * p * r / (p + r) if p + r else 0.0

def qa(kb, docs, k=10):
    """Multi-hop question per supplier: 'Which plants are affected if <supplier> fails?'
    Every method reads facts through the same imperfect extractor."""
    ext, wrong, per_doc = extract(docs)
    _, cl_n = er_quality(docs, "normalised"); _, cl_f = er_quality(docs, "fuzzy", 0.95)
    rd = lambda ds: [per_doc[d["id"]] for d in ds if per_doc[d["id"]]]
    res = defaultdict(list); cost = defaultdict(list)
    for s in kb["suppliers"]:
        gold = gold_impact(kb, s)
        if not gold: continue
        got = lexical(docs, f"Which plants are affected if {s} fails?", k)
        res["flat top-10"].append(f1(answer_from_facts(rd(got), {s}), gold)); cost["flat top-10"].append(len(got))
        for name, same in (("iterative retrieval", lambda x: x == s), ("iterative retrieval + normalised names", lambda x: norm(x) == norm(s))):
            seen = lexical(docs, s, k); parts = {t[2] for t in rd(seen) if t[1] == "SUPPLIES" and same(t[0])}
            hop2 = [d for p in sorted(parts) for d in lexical(docs, f"Part {p} is used in", 4) if d["fact"][0] == p]
            prods = {t[2] for t in rd(hop2) if t[1] == "USED_IN"}
            hop3 = [d for pr in sorted(prods) for d in lexical(docs, f"{pr} is assembled at", 3) if d["fact"][0] == pr]
            forms = {t[0] for t in rd(seen) if t[1] == "SUPPLIES" and same(t[0])} | {s}
            res[name].append(f1(answer_from_facts(rd(seen + hop2 + hop3), forms), gold)); cost[name].append(len(seen) + len(hop2) + len(hop3))
        for name, cl in (("graph, exact names", None), ("graph, normalised names", cl_n), ("graph, fuzzy ER 0.95", cl_f)):
            forms = {s} if cl is None else {x for x in cl if cl[x] == cl.get(s)}
            res[name].append(f1(answer_from_facts(ext, forms), gold)); cost[name].append(0)
    return {n: {"questions": len(v), "mean_f1": round(sum(v) / len(v), 4), "exact": round(sum(x == 1.0 for x in v) / len(v), 4),
                "docs_read_per_question": round(sum(cost[n]) / len(cost[n]), 1)} for n, v in res.items()}

def global_question(kb, docs):
    """'How many plants does each supplier put at risk?' is an aggregate over the whole corpus.
    Mean absolute error of the per-supplier count, and whether the top supplier is right."""
    ext, _, _ = extract(docs); out = {}
    for name, m in (("graph, exact names", "exact"), ("graph, normalised names", "normalised"), ("graph, fuzzy ER 0.95", "fuzzy")):
        _, cl = er_quality(docs, m, 0.95); err = []; pred = {}
        for s in kb["suppliers"]:
            forms = {x for x in cl if cl[x] == cl.get(s)} | {s}
            pred[s] = len(answer_from_facts(ext, forms)); err.append(abs(pred[s] - len(gold_impact(kb, s))))
        gold_top = max(kb["suppliers"], key=lambda s: (len(gold_impact(kb, s)), s)); top = max(kb["suppliers"], key=lambda s: (pred[s], s))
        out[name] = {"mean_abs_error_plants": round(sum(err) / len(err), 3), "top_supplier_correct": top == gold_top}
    out["flat retrieval"] = "cannot answer without reading all %d documents" % len(docs)
    return out

# ---------- ontology / shape validation ----------
SHAPES = {"SUPPLIES": ("Supplier", "Part"), "USED_IN": ("Part", "Product"), "MADE_AT": ("Product", "Plant")}
def typeof(x):
    if re.match(r"^P-\d+$", x): return "Part"
    if x.startswith("Model "): return "Product"
    if x.startswith("Plant "): return "Plant"
    return "Supplier"

def validate(triples):
    viol = []; made = defaultdict(set)
    for s, r, o in triples:
        dom, rng_ = SHAPES[r]
        if typeof(s) != dom or typeof(o) != rng_: viol.append(("domain/range", (s, r, o)))
        if r == "MADE_AT": made[s].add(o)
    viol += [("cardinality MADE_AT = 1", (p, "MADE_AT", tuple(sorted(v)))) for p, v in made.items() if len(v) > 1]
    return viol

def ontology_check(kb, docs):
    ext, wrong, _ = extract(docs); v = validate(ext); flagged = set()
    for kind, t in v:
        if kind == "domain/range": flagged.add(t)
        else: flagged |= {(t[0], "MADE_AT", o) for o in t[2]}
    return {"extracted_triples": len(ext), "violations": len(v),
            "injected_errors": {k: {"injected": len(w), "flagged": sum(x in flagged for x in w)} for k, w in sorted(wrong.items())}}

def experiment():
    kb = build(); docs = corpus(kb)
    er = {f"{m} {t if m == 'fuzzy' else ''}".strip(): er_quality(docs, m, t)[0] for m, t in (("exact", 0), ("normalised", 0), ("fuzzy", 0.90), ("fuzzy", 0.95), ("fuzzy", 0.98))}
    er["fuzzy 0.95 without blocking"] = er_quality(docs, "fuzzy", 0.95, block=False)[0]
    return {"corpus": {"suppliers": len(kb["suppliers"]), "documents": len(docs), "triples": len(kb["triples"])},
            "entity_resolution": er, "multi_hop_qa": qa(kb, docs), "global_question": global_question(kb, docs),
            "ontology": ontology_check(kb, docs)}
