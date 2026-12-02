import unittest
from . import assistant, scale

class Assistant(unittest.TestCase):
    def test_deletion(self):
        d = assistant.deletion(n=200)
        self.assertEqual(d["primary_only"]["720h"], 4.0); self.assertEqual(d["propagated_crypto_shred"]["720h"], 0.0)
        self.assertLess(d["propagated_crypto_shred"]["24h"], d["propagated"]["24h"])
    def test_context(self):
        c = assistant.context_budget(n_cases=300)
        self.assertGreater(c["relevance_dedupe"]["needed_fact_recall"], c["relevance"]["needed_fact_recall"])
        self.assertGreater(c["relevance"]["needed_fact_recall"], c["recency"]["needed_fact_recall"])

class Scale(unittest.TestCase):
    def test_estimates(self):
        e = scale.estimates(); self.assertLess(e["gpus_at_peak_with_prefix_cache"], e["gpus_at_peak_no_cache"])
    def test_admission(self):
        f, a = scale.day("fifo"), scale.day("admission")
        self.assertGreater(a["admitted_interactive_within_slo"], f["interactive_within_slo"]); self.assertEqual(a["batch_left_at_midnight"], 0)

if __name__ == "__main__":
    unittest.main()
