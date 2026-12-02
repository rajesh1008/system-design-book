import unittest
from . import toolcall, twin, differential, stats, pareto
class T(unittest.TestCase):
    def test_toolcall(self):
        r = toolcall.score(); self.assertEqual(r["structured_agrees_with_truth"], r["cases"]); self.assertLess(r["exact_match_agrees_with_truth"], r["cases"])
    def test_twin(self):
        b = twin.run(3_000); self.assertLess(b["success"], 0.95)
        self.assertGreater(b["success"], twin.run(3_000, retries=0)["success"])
        self.assertEqual(twin.contention()["oversold"], 0)
    def test_differential(self):
        d = differential.differential(5_000); self.assertGreater(d["disagreements"], 0); self.assertTrue(d["all_at_24h_illness"])
        self.assertEqual(differential.metamorphic(differential.v1, 1_000), 0)
    def test_stats(self):
        self.assertAlmostEqual(stats.zero_failure_upper(1000), 0.002991, places=5)
        lo, hi = stats.beta_interval(45, 50, 20_000); self.assertLess(lo, 0.9); self.assertGreater(hi, 0.9)
        s = stats.sprt_study(300); self.assertLess(s["true_p=0.9"]["mean_n"], stats.fixed_n())
    def test_pareto(self):
        f = pareto.frontier(); self.assertNotIn("large+2 judges", f); self.assertIn("router+verifier", f)
if __name__ == "__main__":
    unittest.main()
