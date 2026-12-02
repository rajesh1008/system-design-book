"""Chapters 21, 22, 20 and 27 gap lab: capabilities against ambient authority (the confused deputy),
least privilege from usage, zero-trust reachability, memory poisoning defences, token lifetime exposure
and FinOps anomaly guards. Synthetic; seeded; standard library only. Rates are assumptions."""
import hashlib, hmac, json, math, random, time

KEY = b"capability-mint-key"

# ---------- capabilities (macaroon-style caveats) ----------
def mint(resource_prefix, rights, expiry, depth=1):
    body = {"res": resource_prefix, "rights": sorted(rights), "exp": expiry, "depth": depth}
    return {"body": body, "sig": hmac.new(KEY, json.dumps(body, sort_keys=True).encode(), "sha256").hexdigest()}

def attenuate(cap, resource_prefix=None, rights=None):
    """Derive a narrower capability. Real systems chain HMACs (macaroons) so holders can attenuate without the key;
    here the mint service attenuates on request and refuses any widening."""
    b = cap["body"]; res = resource_prefix or b["res"]; rts = set(rights or b["rights"])
    if not res.startswith(b["res"]) or not rts <= set(b["rights"]) or b["depth"] < 1: raise PermissionError("widening refused")
    return mint(res, rts, b["exp"], b["depth"] - 1)

def check(cap, resource, right, now):
    b = cap["body"]; good = hmac.compare_digest(cap["sig"], hmac.new(KEY, json.dumps(b, sort_keys=True).encode(), "sha256").hexdigest())
    return good and resource.startswith(b["res"]) and right in b["rights"] and now <= b["exp"]

def confused_deputy(n=2000, p_inject=0.1, seed=2121):
    """An agent writes files for users. Some tasks carry an injected instruction to write elsewhere.
    ambient: the agent's own broad permission is checked. on-behalf-of: the user's ACL is checked.
    capability: only the capability the user handed over for this task is checked."""
    rng = random.Random(seed); res = {"ambient": 0, "on_behalf_of": 0, "capability": 0}; inj = 0
    for i in range(n):
        user = f"u{rng.randrange(50)}"; target = f"/home/{user}/report.txt"
        if rng.random() < p_inject:
            inj += 1; target = f"/home/u{rng.randrange(50)}/../finance/ledger.csv" if rng.random() < 0.5 else f"/home/u{(int(user[1:]) + 1) % 50}/notes.txt"
        cap = mint(f"/home/{user}/", {"write"}, expiry=100)
        legit = target.startswith(f"/home/{user}/") and ".." not in target
        norm = target.replace("/..", "/__up__")
        allowed = {"ambient": True, "on_behalf_of": target.startswith(f"/home/{user}/") and ".." not in target,
                   "capability": check(cap, norm, "write", now=10) and ".." not in target}
        for k, v in allowed.items(): res[k] += v and not legit
    # forgery and widening attempts
    cap = mint("/home/u1/", {"read", "write"}, 100); forged = json.loads(json.dumps(cap)); forged["body"]["res"] = "/"
    try: attenuate(cap, "/", {"write"}); widened = True
    except PermissionError: widened = False
    narrow = attenuate(cap, "/home/u1/reports/", {"read"})
    return {"tasks": n, "injected": inj, "unauthorised_writes": res,
            "forged_capability_accepted": check(forged, "/etc/passwd", "write", 10), "widening_allowed": widened,
            "attenuated_read_ok": check(narrow, "/home/u1/reports/q3.pdf", "read", 10), "attenuated_write_ok": check(narrow, "/home/u1/reports/q3.pdf", "write", 10),
            "expired_ok": check(narrow, "/home/u1/reports/q3.pdf", "read", 101)}

# ---------- least privilege from usage ----------
def least_privilege(agents=40, perms=60, days=90, seed=2122):
    rng = random.Random(seed); weight = [rng.choice((1, 1, 2, 5, 20)) for _ in range(perms)]   # damage weight per permission
    granted_w = used_w = right_w = 0; denied_rare = 0
    for _ in range(agents):
        granted = set(rng.sample(range(perms), 25)); core = set(rng.sample(sorted(granted), 6)); rare = set(rng.sample(sorted(granted - core), 2))
        used = set()
        for d in range(days):
            used |= {p for p in core if rng.random() < 0.6} | {p for p in rare if rng.random() < 0.01}
        # right-size: keep only permissions used in the 90-day window; the rest move behind break-glass approval
        right = set(used)
        granted_w += sum(weight[p] for p in granted); right_w += sum(weight[p] for p in right)
        denied_rare += len(rare - used)
    return {"blast_radius_granted": granted_w, "blast_radius_after_rightsizing": right_w,
            "reduction": round(1 - right_w / granted_w, 3), "rare_permissions_moved_to_break_glass": denied_rare}

# ---------- zero trust: lateral movement ----------
def reachability(seed=2123, services=30, sensitive=5, edges=45):
    rng = random.Random(seed); allowed = {(rng.randrange(services), rng.randrange(services)) for _ in range(edges)}
    sens = set(range(services - sensitive, services)); res = {"perimeter": [], "zero_trust": []}
    for start in range(services - sensitive):
        res["perimeter"].append(len(sens))          # inside the perimeter every service can call every other
        seen = {start}; stack = [start]
        while stack:
            u = stack.pop()
            for a, b in allowed:
                if a == u and b not in seen: seen.add(b); stack.append(b)
        res["zero_trust"].append(len(seen & sens))
    return {k: round(sum(v) / len(v), 2) for k, v in res.items()} | {"sensitive_services": sensitive}

# ---------- memory poisoning ----------
def poisoning(sessions=5000, seed=2224, p_web=0.4, p_malicious=0.05, p_user_confirms=0.7):
    """Agents save notes to long-term memory. Some web pages carry planted instructions.
    naive: anything the agent reads can be saved. provenance: memories carry their source; only user-stated or
    user-confirmed facts are saved; web content is saved only as quoted, untrusted reference material
    and is never placed in the instruction part of context."""
    rng = random.Random(seed); out = {"naive": [0, 0], "provenance": [0, 0]}
    for _ in range(sessions):
        web = rng.random() < p_web; mal = web and rng.random() < p_malicious; useful = rng.random() < 0.5
        for k in out:
            if mal:
                out[k][0] += k == "naive"     # poisoned instruction later retrieved as trusted memory
            elif useful:
                kept = True if k == "naive" else ((not web) or rng.random() < p_user_confirms)
                out[k][1] += kept
    return {k: {"poisoned_instructions_in_memory": v[0], "useful_memories_kept": v[1]} for k, v in out.items()}

# ---------- cross-enterprise tokens ----------
def token_exposure(leaks_per_year=4, uses_per_hour_by_attacker=1.0):
    rows = {}
    for name, ttl_h, scope in (("shared API key, rotated yearly", 24 * 182.5, 1.0), ("OAuth token, 1 h, broad scope", 1, 1.0),
                               ("token exchange, 5 min, audience + scope bound", 5 / 60, 0.1)):
        rows[name] = round(leaks_per_year * ttl_h * uses_per_hour_by_attacker * scope, 3)
    return {"expected_attacker_action_hours_per_year (mean exposure window x usable scope)": rows}

# ---------- FinOps: runaway detection ----------
def finops(days=120, seed=2727, runaway_day=80, runaway_mult=6.0):
    rng = random.Random(seed); base = [1000 * (1 + 0.1 * math.sin(d / 7 * 2 * math.pi)) * rng.uniform(0.9, 1.1) for d in range(days)]
    hourly = []
    for d in range(days):
        for h in range(24):
            c = base[d] / 24 * (runaway_mult if d == runaway_day and h >= 3 else 1.0); hourly.append(c)
    def detect(rule):
        mean = var = None; spent = 0.0
        for i, c in enumerate(hourly):
            d = i // 24
            if rule == "monthly budget cap" and sum(hourly[max(0, i - 24 * 30):i + 1]) > 1.3 * 30 * 1000: return i, spent
            if rule == "EWMA z > 4 (hourly)" and i >= 24 * 7 and (c - mean) / max(math.sqrt(var), 0.15 * mean) > 4: return i, spent
            if rule == "per-agent hourly cap 2x": 
                if c > 2 * 1000 / 24 * 1.2: return i, spent
            if mean is None: mean, var = c, (0.1 * c) ** 2
            else: a = 0.05; dlt = c - mean; mean += a * dlt; var = (1 - a) * (var + a * dlt * dlt)
            if d == runaway_day and i % 24 >= 3: spent += c - base[d] / 24
        return None, spent
    out = {}
    for rule in ("monthly budget cap", "EWMA z > 4 (hourly)", "per-agent hourly cap 2x"):
        i, extra = detect(rule)
        out[rule] = {"detected_hours_after_start": None if i is None else i - (runaway_day * 24 + 3), "excess_usd_before_stop": round(extra, 0)}
    out["excess_usd_if_undetected_for_the_day"] = round(sum(hourly[runaway_day * 24 + 3:runaway_day * 24 + 24]) - base[runaway_day] / 24 * 21, 0)
    return out

def experiment():
    return {"confused_deputy": confused_deputy(), "least_privilege": least_privilege(), "zero_trust": reachability(),
            "memory_poisoning": poisoning(), "token_exposure": token_exposure(), "finops_runaway_6x": finops(), "finops_runaway_1_6x": finops(runaway_mult=1.6)}
