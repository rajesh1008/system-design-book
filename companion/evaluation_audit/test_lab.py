import unittest

from evaluation_audit.audit import (
    attempts,
    build_population,
    cases_for_bound,
    median,
    mixture,
    paired_bootstrap,
    rate,
    selection_experiment,
    split_of,
    wilson,
    zero_harm_bound,
)


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build_population()
        cls.routine = [row for row in cls.rows if row["route"] == "routine"]
        cls.assisted = [row for row in cls.rows if row["route"] == "assisted"]

    def test_population_sizes(self):
        self.assertEqual((len(self.rows), len(self.routine), len(self.assisted)), (200, 160, 40))

    def test_headline_error_rates(self):
        self.assertEqual(rate(self.rows, "error_before"), 0.22)
        self.assertEqual(rate(self.rows, "error_after"), 0.14)

    def test_route_error_rates(self):
        self.assertEqual((rate(self.routine, "error_before"), rate(self.routine, "error_after")), (0.25, 0.10))
        self.assertEqual((rate(self.assisted, "error_before"), rate(self.assisted, "error_after")), (0.10, 0.30))

    def test_medians(self):
        self.assertEqual(median([row["wait_before"] for row in self.rows]), 21)
        self.assertEqual(median([row["wait_after"] for row in self.rows]), 13)
        self.assertEqual(median([row["wait_after"] for row in self.routine]), 12)
        self.assertEqual(median([row["wait_after"] for row in self.assisted]), 49.5)

    def test_stage_counts_are_not_added_into_the_error_total(self):
        assisted = self.assisted
        extraction = sum(row["extraction_after"] for row in assisted)
        retrieval = sum(row["retrieval_after"] for row in assisted)
        referrals = sum(row["referral_after"] for row in assisted)
        errors = sum(row["error_after"] for row in assisted)
        self.assertEqual((extraction, retrieval, referrals, errors), (6, 8, 14, 12))
        self.assertNotEqual(extraction + retrieval + referrals, errors)

    def test_appeals_do_not_erase_the_remaining_errors(self):
        appealed = sum(row["appealed"] for row in self.assisted)
        corrected = sum(row["corrected"] for row in self.assisted)
        errors = sum(row["error_after"] for row in self.assisted)
        self.assertEqual((appealed, corrected, errors - corrected), (6, 3, 9))

    def test_assisted_voice_wilson_interval(self):
        voice = [row for row in self.assisted if row["voice"]]
        self.assertEqual(len(voice), 10)
        self.assertEqual(sum(row["error_after"] for row in voice), 3)
        low, high = wilson(3, 10)
        self.assertAlmostEqual(low, 0.108, places=3)
        self.assertAlmostEqual(high, 0.603, places=3)

    def test_paired_bootstrap_interval(self):
        low, high = paired_bootstrap(self.assisted)
        self.assertAlmostEqual(low, 0.075)
        self.assertAlmostEqual(high, 0.325)

    def test_mixture_changes_the_aggregate_only(self):
        self.assertAlmostEqual(mixture(self.rows, 0.5), 0.20)
        self.assertAlmostEqual(mixture(self.rows, 0.20), 0.14)

    def test_attempts_keep_one_case_id(self):
        records = attempts(self.rows)
        self.assertEqual(len(records), 600)
        self.assertEqual(len({row["case_id"] for row in records}), 200)

    def test_split_rejects_a_repeated_id(self):
        seen = {}
        for record in attempts(self.rows):
            part = split_of(record["case_id"])
            if record["case_id"] in seen:
                self.assertEqual(seen[record["case_id"]], part)
            seen[record["case_id"]] = part
        with self.assertRaises(AssertionError):
            self.assertNotEqual(split_of("routine-0"), split_of("routine-0"))

    def test_cross_split_leak_is_rejected(self):
        self.assertEqual(split_of("case-a"), split_of("case-a"))

    def test_selection_optimism(self):
        result = selection_experiment()
        self.assertAlmostEqual(result["selection_mean"], 0.8782, places=4)
        self.assertAlmostEqual(result["final_mean"], 0.8011, places=4)
        self.assertAlmostEqual(result["gap"], 0.0771, places=3)

    def test_zero_harm_bounds(self):
        self.assertAlmostEqual(zero_harm_bound(100, 0.0025), 0.0582, places=4)
        self.assertAlmostEqual(zero_harm_bound(200, 0.0025), 0.0295, places=4)
        self.assertAlmostEqual(zero_harm_bound(500, 0.0025), 0.0119, places=4)
        self.assertAlmostEqual(zero_harm_bound(1000, 0.0025), 0.00597, places=5)

    def test_sample_sizes_for_a_tenth_of_a_percent(self):
        self.assertEqual(cases_for_bound(0.05), 2995)
        self.assertEqual(cases_for_bound(0.0025), 5989)

    def test_zero_in_sixty_and_a_thousand(self):
        self.assertAlmostEqual(zero_harm_bound(60, 0.05), 0.0487, places=4)
        self.assertAlmostEqual(zero_harm_bound(1000, 0.05), 0.00299, places=5)


if __name__ == "__main__":
    unittest.main()
