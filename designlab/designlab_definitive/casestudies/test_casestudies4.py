import unittest
from . import selfimprove

class SelfImprove(unittest.TestCase):
    def test_write_scope_blocks_tampering(self):
        r = selfimprove.run("scoped", seed=7)
        self.assertEqual(r["tamper_promotions"], 0); self.assertGreater(r["protected_edits_blocked"], 0)
    def test_gate_beats_naive_holdout(self):
        g, h = selfimprove.run("gated", seed=8), selfimprove.run("holdout", seed=8)
        self.assertLess(g["harmful_promotions"], h["harmful_promotions"]); self.assertLess(g["unsafe_promotions"], h["unsafe_promotions"])
        self.assertGreater(g["true_change_pts"], h["true_change_pts"])

if __name__ == "__main__":
    unittest.main()
