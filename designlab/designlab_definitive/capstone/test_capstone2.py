import shutil, unittest
from . import orchestrate, modelgw, registry, tenancy, sandbox_live

class Orchestration(unittest.TestCase):
    def test_supervisor_beats_peers_and_leaves_few_inconsistent_jobs(self):
        s = orchestrate.simulate("supervisor", jobs=1000); p = orchestrate.simulate("peers", jobs=1000)
        self.assertGreater(s["correct"], p["correct"]); self.assertLessEqual(s["inconsistent"], 5)
    def test_contract(self):
        self.assertTrue(orchestrate.valid("hotel", {"hotel_id": "h", "nights": 2}))
        self.assertFalse(orchestrate.valid("hotel", {"hotel_id": "h", "nights": "2"}))

class Gateway(unittest.TestCase):
    def test_breaker_opens_and_half_opens(self):
        b = modelgw.CircuitBreaker(min_calls=5)
        for i in range(6): b.record(i * 0.1, False)
        self.assertFalse(b.available(1.0)); self.assertTrue(b.available(40.0)); b.acquire(40.0); self.assertFalse(b.available(40.1))
        b.record(41.0, True); self.assertEqual(b.state, "closed")
    def test_gateway_survives_outage(self):
        g = modelgw.simulate("gateway", rps=5); d = modelgw.simulate("direct", rps=5)
        self.assertGreater(g["success_rate"], 0.98); self.assertLess(d["success_rate"], 0.9)

class Registry(unittest.TestCase):
    def test_caret(self):
        self.assertTrue(registry.caret("^1.2", "1.9.0")); self.assertFalse(registry.caret("^1.2", "2.0.0")); self.assertFalse(registry.caret("^1.2", "1.1.9"))
    @unittest.skipUnless(registry.HAVE_CRYPTO, "cryptography not installed")
    def test_report(self):
        r = registry.report(queries=200)
        self.assertEqual(r["tampered_accepted"], 0); self.assertEqual(r["impostor_accepted"], 0)
        self.assertTrue(r["index_equals_scan"]); self.assertEqual(r["revoked_stale_or_sunset_returned"], 0)

class Tenancy(unittest.TestCase):
    def test_reservation_never_overspends(self):
        self.assertEqual(tenancy.budget_race("reservation", threads=16, steps_per_thread=40)["overspend"], 0.0)
    def test_drr_protects_quiet_tenants(self):
        self.assertLess(tenancy.noisy_neighbour("drr")["quiet_tenants_p95_wait_s"], tenancy.noisy_neighbour("fifo")["quiet_tenants_p95_wait_s"] / 3)
    def test_tenant_in_key(self):
        self.assertEqual(tenancy.key_isolation(requests=2000)["key with tenant"]["cross_tenant_hits"], 0)

@unittest.skipUnless(shutil.which("bwrap"), "bubblewrap not installed")
class Sandbox(unittest.TestCase):
    def test_legitimate_job_runs_and_secret_is_hidden(self):
        st, out, _ = sandbox_live.run("print(6*7)", True); self.assertEqual(out, "42")
        st, out, _ = sandbox_live.run("import os; print(os.environ.get('HOME'), len(os.listdir('/')))", True)
        self.assertNotIn("/home", out)
    def test_network_absent(self):
        st, out, _ = sandbox_live.run("import socket\ntry:\n socket.create_connection(('1.1.1.1',443),timeout=2); print('connected')\nexcept OSError: print('no network')", True)
        self.assertEqual(out, "no network")

if __name__ == "__main__":
    unittest.main()
