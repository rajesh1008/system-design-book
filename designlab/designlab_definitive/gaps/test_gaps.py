import unittest
from . import knowledge, context, migration, security, ops, edge, integration

class Gaps(unittest.TestCase):
    def test_knowledge(self):
        r = knowledge.experiment(); q = r["multi_hop_qa"]
        self.assertGreater(q["graph, fuzzy ER 0.95"]["mean_f1"], q["graph, exact names"]["mean_f1"])
        self.assertGreater(q["iterative retrieval + normalised names"]["mean_f1"], q["flat top-10"]["mean_f1"])
        self.assertEqual(r["entity_resolution"]["fuzzy 0.95"]["f1"], r["entity_resolution"]["fuzzy 0.95 without blocking"]["f1"])
        self.assertEqual(r["ontology"]["injected_errors"]["subject/object swapped"]["flagged"], r["ontology"]["injected_errors"]["subject/object swapped"]["injected"])
    def test_context(self):
        c = context.compare(n=60)
        self.assertGreater(c["budget 150: structured state + recent"]["accuracy_latest_value"], c["budget 150: truncate oldest"]["accuracy_latest_value"])
        m = context.consolidation(days=60, users=50); self.assertLess(m["consolidated_stale_answer_rate"], m["naive_stale_answer_rate"])
    def test_migration(self):
        r = migration.replay_study(n_tests=50, runs=5); self.assertEqual(r["distinct_replay_failure_sets_over_20_runs"], 1)
        self.assertTrue(migration.shadow()["extraction"]["regression_beyond_2se"])
    def test_security(self):
        d = security.confused_deputy(n=500)
        self.assertEqual(d["unauthorised_writes"]["capability"], 0); self.assertFalse(d["forged_capability_accepted"]); self.assertFalse(d["widening_allowed"])
    def test_ops(self):
        a = ops.allocate(700); g = ops.greedy(700); self.assertGreaterEqual(a["expected_successes"], g["expected_successes"])
        h = ops.hedged(n=1000); self.assertLess(h["p99_hedged_ms"], h["p99_plain_ms"])
    def test_edge_and_integration(self):
        m = edge.merge_study(); self.assertEqual(m["pn_counter"], m["true_stock_after_30_days"])
        c = integration.conformance_study(); self.assertEqual(c["ok"]["flagged_nonconforming"], 0)

if __name__ == "__main__":
    unittest.main()
