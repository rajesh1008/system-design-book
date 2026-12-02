import unittest
from . import actors, allocation, negotiation, voting, dynamics, teameval
class T(unittest.TestCase):
    def test_actor(self):
        r = actors.many(200); self.assertGreater(r["shared_state_runs_overspent"], 0); self.assertEqual(r["actor_runs_overspent"], 0)
    def test_allocation(self):
        r = allocation.compare(range(5)); self.assertEqual(r["contract_net_capability_failures"], 0)
        self.assertGreaterEqual(r["contract_net_mean_ratio_to_optimal"], 1.0)
        self.assertEqual(len(allocation.plan_conflicts({"a": [("r", 0, 10)], "b": [("r", 10, 20)]})), 0)
    def test_negotiation(self):
        self.assertEqual(negotiation.exhaustive_versions()[1], 0)
        d = negotiation.tamper_demo(); self.assertTrue(d["genuine"]["ok"]); self.assertFalse(d["tampered"]["ok"])
        self.assertEqual(d["genuine"]["usable_capabilities"], ["quote_room"])
    def test_voting(self):
        self.assertAlmostEqual(voting.majority_independent(1, 0.7), 0.7)
        self.assertGreater(voting.majority_correlated(9, 0.7, 0.0), voting.majority_correlated(9, 0.7, 0.6))
    def test_dynamics(self):
        s = dynamics.sweep(); self.assertLess(s["switch_prob=0.05"], s["switch_prob=1.0"])
    def test_shapley_efficiency(self):
        sh = teameval.shapley(); self.assertAlmostEqual(sum(sh.values()), teameval.v(teameval.AGENTS) - teameval.v(()), places=6)
if __name__ == "__main__":
    unittest.main()
