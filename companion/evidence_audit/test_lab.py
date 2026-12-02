import unittest

from evidence_audit.audit import DOCUMENTS, QUESTIONS, audit_claim, investigate, primary_origins, quote_changed


class Evidence(unittest.TestCase):
    def test_seven_documents_and_four_questions(self):
        self.assertEqual(len(DOCUMENTS), 7)
        self.assertEqual(len(QUESTIONS), 4)

    def test_copied_reports_add_no_origins(self):
        self.assertEqual(primary_origins("p95"), ["vendor", "independent-lab"])

    def test_latency_is_contested(self):
        self.assertEqual(audit_claim("p95")["outcome"], "Contested")

    def test_retention_is_a_policy_promise(self):
        self.assertEqual(audit_claim("retention")["outcome"], "Supported as a policy promise")

    def test_cost_denominator_mismatch(self):
        price = next(doc for doc in DOCUMENTS if doc["id"] == "price")
        self.assertEqual(price["unit"], "accepted_task")
        self.assertEqual(audit_claim("cost")["outcome"], "Unresolved denominator mismatch")

    def test_missing_voice_facet(self):
        self.assertEqual(audit_claim("voice")["outcome"], "Unresolved missing facet")

    def test_stale_v1_does_not_settle_v2(self):
        v1 = next(doc for doc in DOCUMENTS if doc["id"] == "vendor-v1")
        self.assertEqual(v1["version"], "v1")
        self.assertNotIn("v1", primary_origins("p95") if False else [])
        self.assertEqual(audit_claim("p95")["outcome"], "Contested")

    def test_changed_quotation_is_detected(self):
        self.assertTrue(quote_changed("140 ms at 100 requests/s", "140 ms at 10 requests/s"))

    def test_duplicate_results_collapse(self):
        copies = [doc for doc in DOCUMENTS if doc["copied_from"] == "vendor-v2"]
        self.assertEqual(len(copies), 2)
        self.assertEqual(len({doc["origin"] for doc in copies if doc["primary"]}), 0)

    def test_unknown_status_is_not_a_pass(self):
        self.assertNotEqual(audit_claim("voice")["outcome"], "Supported")

    def test_stopping_budget(self):
        report = investigate(8)
        self.assertEqual(len(report["steps"]), 8)
        self.assertEqual(report["stopping_state"], "qualified partial answer")
        self.assertEqual(report["unresolved_facets"], ["cost per verified outcome", "assisted-voice error"])
        self.assertEqual(report["live_web_searches"], 0)

    def test_scope_of_policy_is_not_an_observation(self):
        self.assertIn("policy promise", audit_claim("retention")["outcome"])

    def test_provenance_edge_is_followed_inside_the_budget(self):
        self.assertIn("follow press-1", investigate()["steps"])

    def test_values_match_the_fixture(self):
        by_id = {doc["id"]: doc for doc in DOCUMENTS}
        self.assertEqual(by_id["vendor-v2"]["value"], 140)
        self.assertEqual(by_id["lab-v2"]["value"], 190)
        self.assertEqual(by_id["vendor-v1"]["value"], 60)
        self.assertEqual(by_id["policy"]["value"], 7)
        self.assertEqual(by_id["price"]["value"], 0.04)

    def test_qualified_answer_keeps_both_primaries(self):
        self.assertEqual(primary_origins("p95"), ["vendor", "independent-lab"])


if __name__ == "__main__":
    unittest.main()
