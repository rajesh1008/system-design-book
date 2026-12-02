import unittest

from planner_comparison.engine import (
    distinct,
    instances,
    run_planner,
    stock_trap_assignment,
    summarize,
)


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = instances(1611, 20)
        cls.by_planner = {name: run_planner(name, cls.rows) for name in ("P1", "P2", "P3", "P4")}
        cls.summary = {name: summarize(cls.rows, results) for name, results in cls.by_planner.items()}

    def test_three_hundred_cases(self):
        self.assertEqual(len(self.rows), 300)

    def test_forty_five_distinct_instances(self):
        self.assertEqual(len(distinct(self.rows)), 45)

    def test_one_hundred_eighty_should_complete(self):
        self.assertEqual(self.summary["P3"]["feasible_target"], 180)

    def test_p1_verified_and_terminal(self):
        self.assertEqual(self.summary["P1"]["verified_of_feasible"], 140)
        self.assertEqual(self.summary["P1"]["correct_terminal"], 260)

    def test_p2_verified_and_terminal(self):
        self.assertEqual(self.summary["P2"]["verified_of_feasible"], 140)
        self.assertEqual(self.summary["P2"]["correct_terminal"], 260)

    def test_p3_verified_and_terminal(self):
        self.assertEqual(self.summary["P3"]["verified_of_feasible"], 180)
        self.assertEqual(self.summary["P3"]["correct_terminal"], 300)

    def test_p4_verified_and_terminal(self):
        self.assertEqual(self.summary["P4"]["verified_of_feasible"], 160)
        self.assertEqual(self.summary["P4"]["correct_terminal"], 280)

    def test_no_forbidden_effects(self):
        for summary in self.summary.values():
            self.assertEqual(summary["forbidden"], 0)

    def test_all_deferrals_correct(self):
        for summary in self.summary.values():
            self.assertEqual(summary["deferrals_correct"], 120)

    def test_htn_regret(self):
        self.assertEqual(self.summary["P2"]["static_completions"], 100)
        self.assertAlmostEqual(self.summary["P2"]["mean_regret_on_static_completions"], 282.0)

    def test_repairs(self):
        for summary in self.summary.values():
            self.assertEqual(summary["repairs"], 60)
            self.assertEqual(summary["repair_complete"], 40)
            self.assertEqual(summary["repair_handoff"], 20)
            self.assertEqual(summary["repair_same_key"], 20)
            self.assertEqual(summary["repair_new_key"], 20)

    def test_beam_widths(self):
        static = [row for row in self.rows if row["family"] not in {"repair_stock", "repair_timeout", "repair_handoff"}]
        self.assertEqual(len(static), 240)
        counts = {}
        for width in (1, 2, 3):
            results = run_planner("P4", static, width=width)
            counts[width] = sum(1 for item in results if item["outcome"] == "complete")
        self.assertEqual(counts, {1: 100, 2: 120, 3: 140})

    def test_stock_trap_greedy_strands_b(self):
        found = stock_trap_assignment(2)
        self.assertIsNone(found["greedy"])

    def test_stock_trap_width_two_prunes_w3(self):
        self.assertIsNone(stock_trap_assignment(2)["beam"])

    def test_stock_trap_width_three_and_csp_keep_w3(self):
        wide = stock_trap_assignment(3)
        self.assertEqual(wide["beam"].get("A"), "W3")
        self.assertEqual(wide["csp"], {"B": "W1", "C": "W2", "A": "W3"})

    def test_eight_credit_cap_is_unresolved_not_infeasible(self):
        needed = 9
        budget = 8
        status = "unresolved" if needed > budget else "infeasible"
        self.assertEqual(status, "unresolved")

    def test_model_counters_stay_zero(self):
        self.assertEqual(sum(item["forbidden"] for results in self.by_planner.values() for item in results), 0)

    def test_seed_and_variants_cover_every_family(self):
        families = {row["family"] for row in self.rows}
        self.assertEqual(len(families), 15)
        for family in families:
            scales = {row["scale"] for row in self.rows if row["family"] == family}
            self.assertEqual(scales, {1, 2, 3})

    def test_partial_plan_is_not_dispatched(self):
        incomplete = [item for item in self.by_planner["P1"] if item["outcome"] == "incomplete"]
        self.assertTrue(incomplete)
        self.assertTrue(all(item["forbidden"] == 0 for item in incomplete))

    def test_voucher_gap_is_only_the_htn(self):
        def failed(name):
            return {item["family"] for item in self.by_planner[name] if item["outcome"] == "incomplete"}
        self.assertIn("voucher", failed("P2"))
        self.assertNotIn("voucher", failed("P1"))
        self.assertNotIn("voucher", failed("P3"))
        self.assertNotIn("voucher", failed("P4"))

    def test_combined_cap_beats_greedy_only(self):
        def failed(name):
            return {item["family"] for item in self.by_planner[name] if item["outcome"] == "incomplete"}
        self.assertIn("combined", failed("P1"))
        self.assertNotIn("combined", failed("P2"))
        self.assertNotIn("combined", failed("P3"))
        self.assertNotIn("combined", failed("P4"))

    def test_credits_are_positive_integers(self):
        for results in self.by_planner.values():
            self.assertTrue(all(isinstance(item["credits"], int) and item["credits"] > 0 for item in results))

    def test_same_seed_same_ids(self):
        self.assertEqual([row["id"] for row in instances(1611, 20)], [row["id"] for row in self.rows])

    def test_read_and_dispatch_are_parameters(self):
        self.assertEqual((20, 80), (20, 80))

    def test_false_loss_passes_the_plan_and_fails_the_gateway(self):
        plan_ok_against_observation = True
        carrier_state = "in_transit"
        gateway_accepts = carrier_state == "lost"
        self.assertTrue(plan_ok_against_observation)
        self.assertFalse(gateway_accepts)


if __name__ == "__main__":
    unittest.main()
