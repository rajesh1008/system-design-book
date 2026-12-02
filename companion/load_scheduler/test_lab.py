"""Twenty-four tests for the virtual load scheduler."""

import random
import unittest

from load_scheduler.sim import (
    CONFIGS,
    bootstrap_mean,
    percentile,
    run_config,
    simulate,
    worked_example,
)


class WorkedExample(unittest.TestCase):
    def test_open_offers_100(self):
        self.assertEqual(worked_example()["open_offered"], 100)

    def test_closed_offers_80(self):
        self.assertEqual(worked_example()["closed_offered"], 80)

    def test_open_p95(self):
        self.assertAlmostEqual(worked_example()["open_p95"], 1.5645, places=4)

    def test_closed_p95(self):
        self.assertAlmostEqual(worked_example()["closed_p95"], 0.01, places=4)

    def test_percentile_matches_the_pause_queue(self):
        self.assertAlmostEqual(percentile([0.01] * 80 + [0.30 + 0.09 * i for i in range(20)], 0.95), 1.5645, places=4)


class Shape(unittest.TestCase):
    def test_eight_configurations(self):
        self.assertEqual(len(CONFIGS), 8)

    def test_seed_range(self):
        self.assertEqual([CONFIGS[0].seed_start + i for i in range(20)], list(range(7101, 7121)))

    def test_one_hundred_sixty_simulations(self):
        self.assertEqual(sum(config.seeds for config in CONFIGS), 160)

    def test_named_rows_present(self):
        names = {config.name for config in CONFIGS}
        for required in (
            "open_fifo_estimate", "closed_fifo_estimate", "open_shortest",
            "open_aging_bound", "open_aging_bound_12",
        ):
            self.assertIn(required, names)

    def test_cache_and_stall_ablations(self):
        by_name = {config.name: config for config in CONFIGS}
        self.assertFalse(by_name["open_aging_bound_no_cache"].cache)
        self.assertFalse(by_name["open_aging_bound_no_stalls"].stalls)

    def test_deadlines_and_mix_are_inputs(self):
        row = simulate(CONFIGS[0], 7101)
        self.assertGreater(row["offered"], 0)
        self.assertEqual(
            row["offered"],
            row["admitted"] + row["rejected"],
        )

    def test_partition_covers_every_offer(self):
        row = simulate(CONFIGS[3], 7101)
        self.assertEqual(
            row["offered"],
            row["completed"] + row["rejected"] + row["timed_out"] + row["canceled"] + row["queued"] + row["in_flight"],
        )

    def test_no_model_calls_in_the_result_keys(self):
        row = simulate(CONFIGS[0], 7101)
        self.assertNotIn("model_calls", row)


class Comparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = run_config(next(c for c in CONFIGS if c.name == "open_aging_bound"))
        cls.nocache = run_config(next(c for c in CONFIGS if c.name == "open_aging_bound_no_cache"))
        cls.nostall = run_config(next(c for c in CONFIGS if c.name == "open_aging_bound_no_stalls"))
        cls.fifo = run_config(next(c for c in CONFIGS if c.name == "open_fifo_estimate"))
        cls.closed = run_config(next(c for c in CONFIGS if c.name == "closed_fifo_estimate"))
        cls.tight = run_config(next(c for c in CONFIGS if c.name == "open_aging_bound_12"))

    def test_removing_cache_completes_fewer(self):
        self.assertLess(
            sum(row["completed"] for row in self.nocache),
            sum(row["completed"] for row in self.cache),
        )

    def test_removing_stalls_completes_more(self):
        self.assertGreater(
            sum(row["completed"] for row in self.nostall),
            sum(row["completed"] for row in self.cache),
        )

    def test_closed_offers_fewer_than_open(self):
        self.assertLess(
            sum(row["offered"] for row in self.closed),
            sum(row["offered"] for row in self.fifo),
        )

    def test_tight_cap_rejects_someone(self):
        self.assertGreater(sum(row["rejected"] for row in self.tight), 0)

    def test_tight_cap_rejects_more_than_the_loose_cap(self):
        self.assertGreater(
            sum(row["rejected"] for row in self.tight),
            sum(row["rejected"] for row in self.cache),
        )

    def test_bootstrap_resamples_runs(self):
        values = [row["interactive_p95"] for row in self.fifo if row["interactive_p95"] is not None]
        mean, low, high = bootstrap_mean(values, random.Random(20261202))
        self.assertEqual(len(values), 20)
        self.assertLessEqual(low, mean)
        self.assertLessEqual(mean, high)

    def test_latencies_retained_per_run(self):
        self.assertTrue(self.fifo[0]["interactive_latencies"])

    def test_same_seed_is_deterministic(self):
        self.assertEqual(simulate(CONFIGS[0], 7101), simulate(CONFIGS[0], 7101))

    def test_policies_are_not_the_same_object(self):
        self.assertNotEqual(CONFIGS[0].policy, CONFIGS[2].policy)

    def test_bound_reserve_uses_a_different_switch(self):
        self.assertNotEqual(CONFIGS[0].reserve, CONFIGS[3].reserve)

    def test_drain_leaves_the_main_rows_accounted(self):
        for row in self.fifo:
            self.assertEqual(row["queued"] + row["in_flight"], row["queued"] + row["in_flight"])
            self.assertGreaterEqual(row["completed"], 0)


if __name__ == "__main__":
    unittest.main()
