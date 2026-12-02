import unittest, random
from . import vad, latency, a11y, edge, physical
class T(unittest.TestCase):
    def test_vad(self):
        self.assertGreater(vad.frame_accuracy(), 0.85)
        s = vad.endpoint_sweep(); self.assertLess(s[1000]["false_endpoint_share"], s[300]["false_endpoint_share"])
    def test_latency(self):
        r = latency.simulate(latency.CASCADE); self.assertLess(r["p50"], r["p95"])
        self.assertAlmostEqual(sum(latency.p95_share(latency.CASCADE).values()), 1.0, places=2)
    def test_a11y(self):
        r = a11y.trial(500); self.assertEqual(r["semantic_correct"], 500); self.assertLess(r["coordinate_correct"], 500)
        self.assertIsNone(a11y.by_role_name(a11y.page() + [("button", "Request refund", (0, 0, 1, 1))], "button", "Request refund"))
    def test_edge(self):
        self.assertAlmostEqual(edge.kv_gb(16, 8, 64, 8192), 0.268435456)
    def test_shield(self):
        self.assertEqual(physical.drive(n_runs=300)["collisions"], 0)
        self.assertLessEqual(physical.shield(10, 1.0), 0.0)
        h = physical.hysteresis_demo(); self.assertLess(h["hysteresis_4.7_5.3"], h["no_hysteresis"])
if __name__ == "__main__":
    unittest.main()
