"""Step 9: the agent registry and capability discovery.

An agent card says what an agent can do, under which constraints, at which version, and who publishes it.
The registry:
  * accepts a card only if it is signed by a trusted publisher key (Ed25519, via the `cryptography`
    package when it is installed; the signature is over the canonical JSON of the card);
  * resolves versions with caret ranges ("^1.2" = >=1.2.0 <2.0.0) and never returns a revoked version;
  * filters by capability, data region, tenant allowlist, cost ceiling and required tool scopes;
  * excludes agents whose heartbeat is older than the TTL, and deprecated versions after their sunset;
  * keeps an inverted index by capability, checked against a brute-force scan.
Card contents and sizes are synthetic.
"""
import json, random, time
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.exceptions import InvalidSignature
    HAVE_CRYPTO = True
except ImportError:                                 # the rest of the module works; signing tests are skipped
    HAVE_CRYPTO = False

CAPS = ["rebook-flight", "refund", "hotel-search", "loyalty-lookup", "translate", "summarize-case", "fraud-score",
        "baggage-trace", "seat-map", "visa-check", "notify-customer", "invoice"]
REGIONS = ["eu", "us", "in"]
SCOPES = ["read:booking", "write:booking", "write:payment", "read:pii", "send:email"]

def canonical(card): return json.dumps({k: v for k, v in card.items() if k != "sig"}, sort_keys=True, separators=(",", ":")).encode()

def parse_ver(v): return tuple(int(x) for x in v.split("."))

def caret(rng, v):
    base = parse_ver(rng.lstrip("^") + ".0" * (2 - rng.count(".")))
    return base <= parse_ver(v) < (base[0] + 1, 0, 0)

class Registry:
    def __init__(self, trusted, ttl=30.0, clock=time.time):
        self.trusted = trusted; self.ttl = ttl; self.clock = clock
        self.cards = {}; self.index = {}; self.revoked = set(); self.heartbeat = {}; self.rejected = []
    def publish(self, card):
        key = self.trusted.get(card.get("publisher"))
        if key is None: self.rejected.append((card.get("id"), "untrusted publisher")); return False
        if HAVE_CRYPTO:
            try: key.verify(bytes.fromhex(card.get("sig", "")), canonical(card))
            except (InvalidSignature, ValueError): self.rejected.append((card.get("id"), "bad signature")); return False
        cid = (card["id"], card["version"]); self.cards[cid] = card
        for c in card["capabilities"]: self.index.setdefault(c, set()).add(cid)
        self.heartbeat[card["id"]] = self.clock(); return True
    def revoke(self, agent_id, version): self.revoked.add((agent_id, version))
    def beat(self, agent_id): self.heartbeat[agent_id] = self.clock()
    def _eligible(self, cid, q, lifecycle=True):
        c = self.cards[cid]; now = self.clock()
        if lifecycle and (cid in self.revoked or now - self.heartbeat.get(c["id"], -1e18) > self.ttl
                          or (c.get("sunset") and now >= c["sunset"])):
            return False
        return (q["capability"] in c["capabilities"] and q["region"] in c["regions"]
                and (not c["tenants"] or q["tenant"] in c["tenants"]) and c["cost_per_call"] <= q["max_cost"]
                and set(q["scopes"]) <= set(c["scopes"]) and (not q.get("version") or caret(q["version"], c["version"])))
    def find(self, q):
        """Indexed lookup: newest eligible version per agent, cheapest first."""
        hits = [cid for cid in self.index.get(q["capability"], ()) if self._eligible(cid, q)]
        return self._newest(hits)
    def scan(self, q, lifecycle=True):
        return self._newest([cid for cid in self.cards if self._eligible(cid, q, lifecycle)])
    def _newest(self, hits):
        best = {}
        for a, v in hits:
            if a not in best or parse_ver(v) > parse_ver(best[a]): best[a] = v
        return sorted(best.items(), key=lambda av: (self.cards[av]["cost_per_call"], av))

def synthetic(n_agents=400, versions=5, seed=9):
    rng = random.Random(seed)
    pubs = {f"pub-{i}": (Ed25519PrivateKey.generate() if HAVE_CRYPTO else None) for i in range(8)}
    cards = []
    for a in range(n_agents):
        caps = rng.sample(CAPS, rng.randint(1, 3)); regions = rng.sample(REGIONS, rng.randint(1, 3))
        tenants = [] if rng.random() < 0.6 else [f"t{rng.randrange(20)}" for _ in range(rng.randint(1, 4))]
        scopes = rng.sample(SCOPES, rng.randint(1, 4)); pub = f"pub-{rng.randrange(8)}"
        for v in range(versions):
            ver = f"{1 + v // 3}.{v % 3}.{rng.randrange(5)}"
            cards.append({"id": f"agent-{a}", "version": ver, "publisher": pub, "capabilities": caps, "regions": regions,
                          "tenants": tenants, "scopes": scopes, "cost_per_call": round(rng.uniform(0.001, 0.05), 4),
                          "endpoint": f"https://agents.example.internal/{a}/{ver}", "sunset": None})
    return pubs, cards

def sign(card, key):
    if HAVE_CRYPTO: card["sig"] = key.sign(canonical(card)).hex()
    return card

def report(seed=9, queries=1000):
    clock = [1000.0]; rng = random.Random(seed + 1)
    pubs, cards = synthetic(seed=seed)
    trusted = {p: (k.public_key() if HAVE_CRYPTO else object()) for p, k in pubs.items()}
    reg = Registry(trusted, clock=lambda: clock[0])
    published = sum(reg.publish(sign(dict(c), pubs[c["publisher"]])) for c in cards)
    # tampering: sign, then change one field (raise scopes, or point the endpoint elsewhere)
    tampered = 0
    for c in rng.sample(cards, 100):
        t = sign(dict(c, id=c["id"] + "-t"), pubs[c["publisher"]])
        if rng.random() < 0.5: t["scopes"] = SCOPES
        else: t["endpoint"] = "https://attacker.example/agent"
        tampered += reg.publish(t)
    impostor = sum(reg.publish(dict(c, id=c["id"] + "-x", publisher="pub-unknown")) for c in cards[:50])
    # revoke 5% of versions, deprecate 5% with a past sunset, let 10% of agents miss their heartbeat
    for c in rng.sample(cards, len(cards) // 20): reg.revoke(c["id"], c["version"])
    for c in rng.sample(cards, len(cards) // 20): reg.cards[(c["id"], c["version"])]["sunset"] = 900.0
    stale = set(rng.sample(sorted({c["id"] for c in cards}), 40))
    clock[0] += 60.0
    for a in {c["id"] for c in cards} - stale: reg.beat(a)
    qs = [{"capability": rng.choice(CAPS), "region": rng.choice(REGIONS), "tenant": f"t{rng.randrange(20)}",
           "max_cost": rng.choice([0.01, 0.03, 0.05]), "scopes": rng.sample(SCOPES, rng.randint(0, 2)),
           "version": rng.choice([None, "^1", "^2"])} for _ in range(queries)]
    t0 = time.perf_counter(); fast = [reg.find(q) for q in qs]; t_idx = time.perf_counter() - t0
    t0 = time.perf_counter(); slow = [reg.scan(q) for q in qs]; t_scan = time.perf_counter() - t0
    bad = sum(1 for res in fast for a, v in res if (a, v) in reg.revoked or a in stale or reg.cards[(a, v)].get("sunset"))
    unfiltered = [reg.scan(q, lifecycle=False) for q in qs]
    bad_unfiltered = sum(1 for res in unfiltered for a, v in res if (a, v) in reg.revoked or a in stale or reg.cards[(a, v)].get("sunset"))
    return {"signatures": "ed25519" if HAVE_CRYPTO else "not checked (cryptography not installed)",
            "cards_offered": len(cards), "cards_published": published,
            "tampered_offered": 100, "tampered_accepted": tampered, "impostor_offered": 50, "impostor_accepted": impostor,
            "queries": queries, "index_equals_scan": fast == slow, "queries_with_results": sum(1 for r in fast if r),
            "revoked_stale_or_sunset_returned": bad, "same_without_lifecycle_filter": bad_unfiltered,
            "lookup_ms_index": round(1000 * t_idx / queries, 3), "lookup_ms_scan": round(1000 * t_scan / queries, 3)}
