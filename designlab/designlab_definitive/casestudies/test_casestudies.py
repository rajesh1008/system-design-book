import unittest
from . import science, marketplace
class T(unittest.TestCase):
    def test_bh(self):
        self.assertEqual(science.bh([0.001, 0.2, 0.03, 0.9], 0.1), {0, 2})
        d = science.discovery_study(40); self.assertLess(d["bh"]["false_discovery_proportion"], d["naive"]["false_discovery_proportion"])
    def test_provenance(self):
        p = science.provenance_demo(); self.assertTrue(p["identical_rerun_same_ids"])
        self.assertEqual(p["seed_change_invalidates"], ["claim", "result"])
    def test_escrow(self):
        e = marketplace.explore(); self.assertEqual(e["violations"], [])
        self.assertIsNone(marketplace.step(("released", 50, 0, 100), "rule_buyer"))
    def test_reputation(self):
        r = marketplace.reputation_study(); self.assertLess(r["bad_rank_naive"], r["bad_rank_verified_bayes"])
if __name__ == "__main__":
    unittest.main()
