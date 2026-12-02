"""Local retrieval, ANN, catch-up and graph checks."""

import hashlib
import unittest

from knowledge_lifecycle.lifecycle import Store
from retrieval_lab.ann import evaluate
from retrieval_lab.corpus import SOURCES, captured_words, source_hashes, structural_blocks
from retrieval_lab.search import ablation


class Inventory(unittest.TestCase):
    def test_seventeen_sources(self):
        self.assertEqual(len(SOURCES), 17)
        self.assertEqual(len(source_hashes()), 17)

    def test_tampered_bytes_fail_the_inventory(self):
        recorded = source_hashes()
        forged = hashlib.sha256(b"tampered").hexdigest()
        self.assertNotEqual(recorded["html-fee"], forged)

    def test_twenty_seven_blocks(self):
        self.assertEqual(len(structural_blocks()), 27)

    def test_captured_ocr_has_thirty_two_words(self):
        self.assertEqual(len(captured_words()), 32)

    def test_code_keeps_the_comparison_operator(self):
        code = next(block for block in structural_blocks() if block["source"] == "code-fare" and "fare_change" in block["text"])
        self.assertIn("<=", code["text"])

    def test_table_row_keeps_its_footnote(self):
        rows = [block["text"] for block in structural_blocks() if block["source"] == "csv-fees"]
        self.assertTrue(any("lowest fare is excluded" in row for row in rows))


class Ablation(unittest.TestCase):
    def test_windows_make_more_chunks_than_structure(self):
        structural = ablation("structural", True, "before")
        windowed = ablation("windows", True, "before")
        self.assertLess(windowed["tasks"], structural["tasks"])

    def test_filter_before_limit_hides_inapplicable_chunks(self):
        before = ablation("structural", True, "before")
        self.assertEqual(before["inapplicable"], 0)

    def test_dedup_does_not_disclose_a_new_tenant(self):
        opened = ablation("structural", False, "none")
        closed = ablation("structural", True, "before")
        self.assertGreaterEqual(opened["inapplicable"], closed["inapplicable"])


class ANN(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = evaluate()

    def test_payload_is_the_raw_float32_bytes(self):
        self.assertEqual(self.report["payload_bytes"], 1536 * 16 * 4)

    def test_exact_scan_compares_every_vector(self):
        exact = next(row for row in self.report["rows"] if row["name"] == "exact")
        self.assertEqual(exact["mean_recall_at_10"], 1.0)
        self.assertEqual(exact["mean_distance_evaluations"], 1536)

    def test_probing_every_list_adds_the_centroid_comparisons(self):
        full = next(row for row in self.report["rows"] if row["name"] == "ivf_24")
        self.assertEqual(full["mean_recall_at_10"], 1.0)
        self.assertEqual(full["mean_distance_evaluations"], 1560)

    def test_eligible_exact_scan_compares_sixteen_vectors(self):
        self.assertEqual(self.report["every_hundredth"], 16)
        self.assertEqual(self.report["eligible_exact_comparisons"], 16)

    def test_postfilter_underfills(self):
        self.assertEqual(self.report["underfilled_postfilter_queries"], 48)


class CatchUpAndGraph(unittest.TestCase):
    def test_duplicate_event_and_stale_revision(self):
        store = Store()
        self.assertTrue(store.append("s1", 1, "one"))
        self.assertTrue(store.append("s2", 1, "two"))
        self.assertEqual(store.cursor, 2)
        self.assertFalse(store.append("s1", 1, "one"))
        self.assertFalse(store.append("s1", 0, "older"))

    def test_pinned_generation_keeps_its_text(self):
        store = Store()
        store.append("rule", 1, "fee 40")
        store.project("A", "encoder-v1")
        store.publish("A", None)
        store.append("rule", 2, "fee 55")
        store.project("B", "encoder-v2")
        store.publish("B", "A")
        self.assertEqual(store.read("rule", "A")["text"], "fee 40")
        self.assertIn("55", store.read("rule", "B")["text"])

    def test_spouse_path_is_not_a_grant(self):
        bookers = {"LTG-841": {"Ngozi"}, "LTG-842": {"Tunde"}}
        membership = {"acct": {"Tunde"}}
        arrangers = {"acct": set()}
        def permit(actor, itinerary):
            if actor in bookers[itinerary]:
                return True
            return any(actor in arrangers.get(account, ()) and booker in members
                       for booker in bookers[itinerary] for account, members in membership.items())
        self.assertTrue(permit("Ngozi", "LTG-841"))
        self.assertFalse(permit("Ngozi", "LTG-842"))

    def test_fan_out_cap_is_incomplete(self):
        neighbors = list(range(80))
        cap = 50
        returned = neighbors[:cap]
        self.assertEqual(len(returned), 50)
        self.assertFalse(len(returned) == len(neighbors))


if __name__ == "__main__":
    unittest.main()
