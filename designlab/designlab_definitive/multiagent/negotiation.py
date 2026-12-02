"""Capability and protocol-version negotiation between agents, with signed agent cards.

Each agent publishes a card: name, organization, protocol versions, capabilities. Cards are signed with an
HMAC key held by the issuing organization's registry (a stand-in for real signatures). Negotiation picks the
highest common protocol version and refuses when there is none or when the card fails verification.
"""
import hmac, hashlib, json, itertools

def sign(card, key):
    body = json.dumps(card, sort_keys=True).encode(); return hmac.new(key, body, hashlib.sha256).hexdigest()

def verify(card, sig, key):
    return hmac.compare_digest(sign(card, key), sig)

def negotiate(mine, theirs_card, sig, trusted_keys, allowed_caps):
    org = theirs_card.get("org"); key = trusted_keys.get(org)
    if key is None: return {"ok": False, "reason": "untrusted organization"}
    if not verify(theirs_card, sig, key): return {"ok": False, "reason": "signature invalid"}
    common = set(mine) & set(theirs_card["versions"])
    if not common: return {"ok": False, "reason": "no common protocol version"}
    caps = sorted(set(theirs_card["capabilities"]) & set(allowed_caps.get(org, ())))
    return {"ok": True, "version": max(common, key=lambda v: tuple(map(int, v.split(".")))), "usable_capabilities": caps}

def exhaustive_versions(universe=("1.0", "1.1", "2.0", "2.1")):
    """For all pairs of non-empty version sets: picked version is in both and maximal; disjoint -> refused."""
    key = b"k"; n = bad = 0
    subsets = [s for r in range(1, len(universe) + 1) for s in itertools.combinations(universe, r)]
    for a, b in itertools.product(subsets, repeat=2):
        card = {"name": "x", "org": "o", "versions": list(b), "capabilities": []}
        r = negotiate(a, card, sign(card, key), {"o": key}, {}); n += 1
        common = set(a) & set(b)
        if common:
            exp = max(common, key=lambda v: tuple(map(int, v.split("."))))
            bad += not (r["ok"] and r["version"] == exp)
        else:
            bad += r["ok"]
    return n, bad

def tamper_demo():
    key = b"partner-registry-key"
    card = {"name": "hotel-agent", "org": "partner", "versions": ["1.1", "2.0"], "capabilities": ["quote_room", "hold_room"]}
    sig = sign(card, key); allowed = {"partner": ["quote_room"]}
    ok = negotiate(["1.0", "1.1"], card, sig, {"partner": key}, allowed)
    forged = dict(card, capabilities=card["capabilities"] + ["issue_refund"])
    bad = negotiate(["1.0", "1.1"], forged, sig, {"partner": key}, allowed)
    return {"genuine": ok, "tampered": bad}
