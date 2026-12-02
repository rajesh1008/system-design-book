"""Step 19, live: three regions as three OS processes, each with its own SQLite database and HTTP server,
replicating a refund ledger, electing a primary with leases and epochs, and surviving a network partition.

What is real and what is not:
  REAL      separate processes, real TCP sockets on localhost, real SQLite commits (synchronous=FULL), real
            timeouts, a real client issuing refunds with idempotency keys and counting acknowledgements.
  EMULATED  the WAN: every inter-region message is delayed by WAN_MS, and a partition is a shared table that
            makes a region's outbound calls to the other side fail (as a dropped route would). All three
            regions run on one host, so there is no independent hardware, power or clock failure.
Three designs are compared under the same partition (the primary is cut off from both replicas, but the
client can still reach it, which is the worst case):
  naive          async replication; the primary keeps accepting writes whatever happens (no lease);
  fenced-async   the primary accepts writes only while a majority has acknowledged its lease; replicas
                 refuse anything from an older epoch; replication is asynchronous;
  fenced-semisync  as fenced-async, and a write is acknowledged only after one replica has stored it.
Measured: acknowledged refunds lost after the failover, writes accepted by the old primary after the new
one was elected (split brain), time from partition to the first write accepted by the new primary, and
client write latency.
"""
import http.client, http.server, json, multiprocessing as mp, os, random, sqlite3, sys, tempfile, threading, time

WAN_MS = 20             # one-way inter-region delay (assumption)
LEASE_S = 1.0           # leader lease; a majority promises not to elect another leader before it expires
HEARTBEAT_S = 0.2
ELECTION_S = 1.5        # a replica that has not heard from a primary this long starts an election
SHIP_S = 0.1            # asynchronous log shipping interval
REGIONS = ["r0", "r1", "r2"]

def _partitioned(pfile, a, b):
    try:
        cut = json.load(open(pfile))
    except (OSError, ValueError):
        return False
    return [a, b] in cut or [b, a] in cut

class Region:
    def __init__(self, name, ports, mode, d, pfile):
        self.name, self.ports, self.mode, self.pfile = name, ports, mode, pfile
        self.db = sqlite3.connect(os.path.join(d, name + ".db"), check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS log (seq INTEGER PRIMARY KEY, key TEXT UNIQUE, amount INTEGER, epoch INTEGER, t REAL)")
        self.lock = threading.RLock()
        self.epoch = 1; self.voted = {}; self.role = "primary" if name == "r0" else "replica"
        self.lease_acks = {}; self.promise_until = 0.0; self.touch()
        self.shipped = {p: 0 for p in REGIONS if p != name}
        self.events = []

    def touch(self):
        """Heard from a leader (or voted): the next election may start only after a randomized timeout, drawn
        once per term so that two replicas rarely stand at the same moment (as in Raft)."""
        self.last_heard = time.time(); self.deadline = self.last_heard + ELECTION_S + random.random() * 1.5

    # ---- networking -------------------------------------------------------------------------------------
    def send(self, peer, path, body, timeout=0.5):
        if _partitioned(self.pfile, self.name, peer):
            time.sleep(timeout); return None                 # dropped route: the caller times out
        time.sleep(WAN_MS / 1000)
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.ports[peer], timeout=timeout)
            c.request("POST", path, json.dumps(body)); r = c.getresponse(); out = json.loads(r.read()); c.close()
            time.sleep(WAN_MS / 1000); return out
        except OSError:
            return None

    def q(self, sql, args=()):
        """Every database call goes through the region lock: one SQLite connection is shared by the threads."""
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def seq(self):
        return self.q("SELECT COALESCE(MAX(seq),0) FROM log")[0][0]

    def has_lease(self):
        if self.mode == "naive": return True
        now = time.time(); fresh = sum(1 for t in self.lease_acks.values() if now - t < LEASE_S)
        return fresh + 1 >= 2                                 # itself plus at least one of two peers

    # ---- primary duties -----------------------------------------------------------------------------------
    def heartbeat_loop(self):
        while True:
            time.sleep(HEARTBEAT_S)
            if self.role != "primary": continue
            for p in self.shipped:
                threading.Thread(target=self._hb, args=(p, self.epoch), daemon=True).start()

    def _hb(self, p, ep):
        t = time.time(); r = self.send(p, "/heartbeat", {"epoch": ep, "from": self.name})
        with self.lock:
            if r and r.get("ok") and ep == self.epoch: self.lease_acks[p] = t
            elif r and r.get("epoch", 0) > self.epoch: self.step_down(r["epoch"])

    def ship_loop(self):
        while True:
            time.sleep(SHIP_S)
            if self.role == "primary":
                for p in self.shipped: self.ship(p)

    def ship(self, p):
        with self.lock:
            if self.role != "primary": return False
            ep = self.epoch
        rows = self.q("SELECT seq,key,amount,epoch,t FROM log WHERE seq>? ORDER BY seq LIMIT 500", (self.shipped[p],))
        if not rows: return True
        r = self.send(p, "/append", {"epoch": ep, "rows": rows})
        if r and r.get("ok"): self.shipped[p] = max(self.shipped[p], rows[-1][0]); return True
        if r and r.get("epoch", 0) > ep:
            with self.lock: self.step_down(r["epoch"])
        return False

    def step_down(self, ep):
        if self.role == "primary": self.events.append(("stepped_down", time.time(), ep))
        self.role = "replica"; self.epoch = max(self.epoch, ep); self.touch()

    # ---- replica duties -----------------------------------------------------------------------------------
    def election_loop(self):
        while True:
            time.sleep(0.05 + random.random() * 0.1)
            if self.role == "primary": continue
            if time.time() < self.deadline: continue
            if time.time() < self.promise_until: continue
            with self.lock:
                ep = self.epoch + 1; self.epoch = ep; self.voted[ep] = self.name; my_seq = self.seq()
            replies = {}
            def ask(p): replies[p] = self.send(p, "/vote", {"epoch": ep, "cand": self.name, "seq": my_seq})
            ts = [threading.Thread(target=ask, args=(p,)) for p in self.shipped]
            for t in ts: t.start()
            for t in ts: t.join()
            votes = 1 + sum(1 for r in replies.values() if r and r.get("granted"))
            with self.lock:
                if votes >= 2 and self.epoch == ep and self.role != "primary":
                    self.role = "primary"; self.lease_acks = {}; self.shipped = {p: self.seq() for p in self.shipped}
                    self.events.append(("elected", time.time(), ep))
                else:
                    self.events.append(("election_lost", time.time(), ep, votes)); self.touch()

    # ---- handlers -----------------------------------------------------------------------------------------
    def handle(self, path, b):
        with self.lock:
            if path == "/heartbeat":
                if b["epoch"] < self.epoch or (b["epoch"] == self.epoch and self.role == "primary"): return {"ok": False, "epoch": self.epoch}
                if b["epoch"] > self.epoch: self.step_down(b["epoch"])
                self.touch(); self.promise_until = time.time() + LEASE_S
                return {"ok": True}
            if path == "/vote":
                ok = (b["epoch"] > self.epoch or (b["epoch"] == self.epoch and self.voted.get(b["epoch"]) in (None, b["cand"]))) \
                     and time.time() >= self.promise_until and b["seq"] >= self.seq() and self.role != "primary"
                if b["epoch"] > self.epoch: self.epoch = b["epoch"]
                if ok: self.voted[b["epoch"]] = b["cand"]; self.touch()
                else: self.events.append(("vote_refused", time.time(), b["epoch"], b["cand"], b["seq"], self.seq(), round(self.promise_until - time.time(), 2), self.role))
                return {"granted": ok, "epoch": self.epoch}
            if path == "/append":
                if self.mode != "naive" and (b["epoch"] < self.epoch or (b["epoch"] == self.epoch and self.role == "primary")):
                    return {"ok": False, "epoch": self.epoch}
                if b["epoch"] > self.epoch or self.role == "primary": self.step_down(max(b["epoch"], self.epoch))
                self.touch()
                for row in b["rows"]:
                    self.db.execute("INSERT OR IGNORE INTO log(seq,key,amount,epoch,t) VALUES (?,?,?,?,?)", row)
                return {"ok": True}
            if path == "/refund":
                if self.role != "primary" or not self.has_lease(): return {"ok": False, "why": "not primary", "role": self.role}
                ep = self.epoch
                cur = self.db.execute("INSERT OR IGNORE INTO log(key,amount,epoch,t) VALUES (?,?,?,?)", (b["key"], b["amount"], ep, time.time()))
                dup = cur.rowcount == 0
        if path == "/refund":
            if self.mode == "fenced-semisync" and not dup:
                if not any(self.ship(p) for p in self.shipped): return {"ok": False, "why": "no replica stored it"}
            return {"ok": True, "epoch": ep, "region": self.name, "duplicate": dup}
        if path == "/state":
            return {"role": self.role, "epoch": self.epoch, "seq": self.seq(), "events": self.events,
                    "keys": [r[0] for r in self.q("SELECT key FROM log")]}
        return {"error": path}

def serve(name, ports, mode, d, pfile):
    reg = Region(name, ports, mode, d, pfile)
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            b = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
            out = json.dumps(reg.handle(self.path, b)).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        def log_message(self, *a): pass
    class S(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address): pass      # a client that timed out and hung up
    srv = S(("127.0.0.1", ports[name]), H)
    for f in (reg.heartbeat_loop, reg.ship_loop, reg.election_loop): threading.Thread(target=f, daemon=True).start()
    srv.serve_forever()

def _call(port, path, body, timeout=1.0):
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        c.request("POST", path, json.dumps(body)); r = json.loads(c.getresponse().read()); c.close(); return r
    except OSError:
        return None

def _free_ports(n):
    import socket
    socks = [socket.socket() for _ in range(n)]
    for s in socks: s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in socks]
    for s in socks: s.close()
    return ports

def run(mode, before_s=3.0, partition_s=6.0, after_s=3.0, rate=100, seed=19):
    random.seed(seed); d = tempfile.mkdtemp(prefix="regions-"); pfile = os.path.join(d, "partition.json")
    json.dump([], open(pfile, "w"))
    ports = dict(zip(REGIONS, _free_ports(3)))
    procs = [mp.Process(target=serve, args=(r, ports, mode, d, pfile), daemon=True) for r in REGIONS]
    for p in procs: p.start()
    time.sleep(1.0)
    acked = {}; lat = []; target = "r0"; n = 0; t0 = time.time(); t_part = t0 + before_s; t_heal = t_part + partition_s
    partitioned = healed = False
    while time.time() < t_heal + after_s:
        now = time.time()
        if not partitioned and now >= t_part:
            json.dump([["r0", "r1"], ["r0", "r2"]], open(pfile, "w")); partitioned = True
        if not healed and now >= t_heal:
            json.dump([], open(pfile, "w")); healed = True
        key = f"refund-{n}"; s = time.time()
        r = _call(ports[target], "/refund", {"key": key, "amount": 100})
        if r and r.get("ok"):
            acked[key] = {"t": s, "region": r["region"], "epoch": r["epoch"]}; lat.append(time.time() - s); n += 1
        else:
            target = REGIONS[(REGIONS.index(target) + 1) % 3]        # try the next region; same key is retried
        time.sleep(max(0.0, 1.0 / rate - (time.time() - s)))
    time.sleep(1.5)
    states = {r: _call(ports[r], "/state", {}, timeout=3) for r in REGIONS}
    for p in procs: p.terminate()
    prim = [r for r, st in states.items() if st and st["role"] == "primary"]
    final = max(prim, key=lambda r: states[r]["epoch"]) if prim else max(REGIONS, key=lambda r: states[r]["epoch"])
    keys = set(states[final]["keys"])
    elected = [e for r in REGIONS for e in states[r]["events"] if e[0] == "elected"]
    t_new = min((e[1] for e in elected), default=None)
    first_new = min((v["t"] for v in acked.values() if v["region"] != "r0" and v["t"] >= t_part), default=None)
    split = sum(1 for v in acked.values() if v["region"] == "r0" and t_new and v["t"] > t_new)
    lat.sort()
    lost = [k for k in acked if k not in keys]
    old = set(states["r0"]["keys"]) if states.get("r0") else set()
    if os.environ.get("REGIONS_DEBUG"):
        for r in REGIONS: print(r, [(e[0], round(e[1] - t_part, 2), *e[2:]) for e in states[r]["events"]], file=sys.stderr)
    return {"mode": mode, "acknowledged": len(acked), "lost_after_failover": len(lost),
            "lost_but_in_old_primary_log": sum(1 for k in lost if k in old),
            "split_brain_writes": split, "new_primary": final, "final_epoch": states[final]["epoch"],
            "seconds_partition_to_new_primary": round(t_new - t_part, 2) if t_new else None,
            "seconds_partition_to_first_new_write": round(first_new - t_part, 2) if first_new else None,
            "write_p50_ms": round(1000 * lat[len(lat) // 2], 1), "write_p99_ms": round(1000 * lat[int(len(lat) * .99)], 1)}

def main():
    out = {m: run(m) for m in ("naive", "fenced-async", "fenced-semisync")}
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
