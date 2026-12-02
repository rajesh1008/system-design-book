import unittest
from . import workload, delegation, review, progress
class T(unittest.TestCase):
    def test_erlang(self):
        self.assertAlmostEqual(workload.erlang_c(1, 0.5), 0.5, places=9)       # M/M/1: P(wait) = rho
        self.assertEqual(workload.service_level(2, 60, 4, 1), 0.0)              # overloaded: a = 4 >= c
        self.assertGreater(workload.reviewers_needed(240, 4, 2, 0.8), workload.reviewers_needed(120, 4, 2, 0.8))
    def test_delegation(self):
        self.assertEqual(delegation.exhaustive_check(), (64, 0))
        self.assertEqual(delegation.evidence_level(150, 150, 0), 1)             # too few cases for level 2
        self.assertLess(delegation.evidence_level(990, 1000, 1), delegation.evidence_level(990, 1000, 0))
    def test_review(self):
        self.assertLess(review.run(show_reco=False)["miss_rate"], review.run()["miss_rate"])
    def test_progress(self):
        q = progress.quantiles(); self.assertLess(q["p50"], q["p90"])
        self.assertGreater(progress.promise_kept("p90"), progress.promise_kept("p50"))
if __name__ == "__main__":
    unittest.main()
