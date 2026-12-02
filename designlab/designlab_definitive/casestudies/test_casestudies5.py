import unittest
from . import fabric, kip, durable, recon

class Fabric(unittest.TestCase):
    def test_registry_knows_all_dependents(self):
        r = fabric.vulnerable_version()
        self.assertEqual(r["fabric"]["unknown_dependents"], 0); self.assertGreater(r["no_fabric"]["missed_copies"], 0)
    def test_cycles_refused_and_graph_acyclic(self):
        r = fabric.composition(); self.assertGreater(r["registrations_refused_for_cycles"], 0); self.assertGreater(r["max_depth"], 1)

class Knowledge(unittest.TestCase):
    def test_prefilter_no_leak_and_best_recall(self):
        r = kip.acl_retrieval(queries=300)
        self.assertGreater(r["no_filter"]["unauthorized_results_shown"], 0)
        self.assertEqual(r["pre_filter"]["unauthorized_results_shown"], 0)
        self.assertGreater(r["pre_filter"]["permitted_relevant_recall"], r["post_filter"]["permitted_relevant_recall"])
    def test_cdc_fresher_than_nightly(self):
        r = kip.freshness(days=3); self.assertLess(r["stale_rate_cdc_5min"], r["stale_rate_nightly"])

class Durable(unittest.TestCase):
    def test_protection_order(self):
        r = durable.failover(inflight=3000)
        for lag in r:
            if lag.startswith("lag"):
                d = r[lag]["duplicate_effects"]
                self.assertGreaterEqual(d["no protection"], d["keys + fencing"]); self.assertGreaterEqual(d["keys + fencing"], d["keys + fencing + reconcile + lease wait"])

class Recon(unittest.TestCase):
    def test_independent_checker_beats_correlated(self):
        r = recon.run(lines=20000, corr=0.6)
        self.assertEqual(r["rules only"]["wrong_postings"], 0)
        self.assertLess(r["maker-checker independent"]["wrong_postings"], r["maker-checker correlated"]["wrong_postings"])
        self.assertLess(r["maker-checker correlated"]["wrong_postings"], r["single agent"]["wrong_postings"])

if __name__ == "__main__":
    unittest.main()
