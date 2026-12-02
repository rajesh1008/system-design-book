import os, shutil, subprocess, unittest
from verification import model, pbt, impl, monitor, policy

F = dict(idempotent=True, check_at_exec=True, reconcile_first=True)
HERE = os.path.dirname(os.path.abspath(__file__))
JAR = os.environ.get("TLA2TOOLS", "/workspace/d3-tools/tlaplus/tla2tools.jar")
JAVA = shutil.which("java") or "/workspace/d3-tools/jdk-21.0.13+9-jre/bin/java"

class ExplicitState(unittest.TestCase):
    def test_fixed_holds_and_counts_match_tlc(self):
        self.assertEqual(model.check(model.FIXED), (375, None))
        self.assertEqual(model.check(model.Config(3, 2, 2, 2, True, True, True)), (3540, None))
        self.assertEqual(model.deadlocks(model.FIXED), [])
    def test_bugs_found(self):
        for flag, inv in (("idempotent", "AtMostOnePayment"), ("check_at_exec", "NoPaymentWithoutApproval"),
                          ("reconcile_first", "LedgerMatchesProvider")):
            _, v = model.check(model.FIXED._replace(**{flag: False}))
            self.assertEqual(v[0], inv)

class Contracts(unittest.TestCase):
    def test_precondition(self):
        env = impl.Env(**F); env.approval = "granted"
        with self.assertRaises(impl.ContractViolation): env.gw.execute_refund("refund-C1", 900)
        with self.assertRaises(impl.ContractViolation): env.gw.execute_refund("C1", 10)
    def test_replay_answered_before_policy(self):
        env = impl.Env(**F); env.approval = "granted"
        self.assertEqual(env.gw.execute_refund("refund-C1", 180)[0], "ok"); env.approval = "expired"
        self.assertEqual(env.gw.execute_refund("refund-C1", 180), ("ok", "r1"))
        self.assertEqual(len(env.provider.payments), 1)

class Monitoring(unittest.TestCase):
    def test_monitor(self):
        m = monitor.Monitor()
        for e in [("approval", "granted"), ("paid", "k", "granted"), ("ledger", "k"), ("quiescent",)]: m.observe(e)
        self.assertEqual(m.violations, [])
        m = monitor.Monitor()
        for e in [("approval", "granted"), ("approval", "expired"), ("paid", "k", "expired")]: m.observe(e)
        self.assertTrue(m.violations)

class PropertyAndModelBased(unittest.TestCase):
    def test_pbt(self):
        self.assertIsNone(pbt.pbt(F, runs=2000)["failed_at_run"])
        r = pbt.pbt({**F, "check_at_exec": False}); self.assertEqual(r["shrunk"], ["Grant", "Claim(0)", "Expire", "Call(0,True)"])
        self.assertIsNotNone(pbt.pbt({**F, "idempotent": False})["failed_at_run"])
        self.assertIsNotNone(pbt.pbt({**F, "reconcile_first": False})["failed_at_run"])
    def test_mbt_finds_implementation_bug(self):
        self.assertIsNone(pbt.mbt(F, model.FIXED, runs=500)["diverged_at_run"])
        self.assertIsNotNone(pbt.mbt({**F, "policy_before_replay": True}, model.FIXED)["diverged_at_run"])

class Policy(unittest.TestCase):
    def test_exhaustive(self):
        self.assertEqual(policy.check(policy.gateway_ok), ([], []))
        bad, _ = policy.check(policy.gateway_buggy)
        self.assertEqual(len(bad), 396)
        self.assertIn((20001, "pending"), bad); self.assertIn((50001, "granted"), bad)

@unittest.skipUnless(os.path.exists(JAR) and os.path.exists(JAVA), "TLC not available")
class TLC(unittest.TestCase):
    def tlc(self, cfg):
        return subprocess.run([JAVA, "-cp", JAR, "tlc2.TLC", "-config", cfg, "-workers", "1", "-cleanup",
                               "-metadir", f"/tmp/tlc_test_{cfg}", "LakeshoreRefund.tla"],
                              cwd=os.path.join(HERE, "tla"), capture_output=True, text=True, timeout=300).stdout
    def test_fixed(self):
        out = self.tlc("Fixed.cfg"); self.assertIn("No error has been found", out); self.assertIn("375 distinct states found", out)
    def test_no_reconcile(self):
        self.assertIn("Invariant LedgerMatchesProvider is violated", self.tlc("NoReconcile.cfg"))
    def test_liveness_needs_heal_fairness(self):
        self.assertIn("Temporal property EventuallySettled was violated", self.tlc("FixedNoHealFairness.cfg"))

if __name__ == "__main__": unittest.main()
