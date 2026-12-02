import unittest
from . import trajectories, clustering, skills, offpolicy, selection, forgetting
class T(unittest.TestCase):
    T = trajectories.generate()
    def test_clustering(self):
        r = clustering.report(self.T, 0.3)
        self.assertGreater(r["ari"], r["exact_text_ari"])
        self.assertEqual(clustering.adjusted_rand([0, 0, 1, 1], [5, 5, 7, 7]), 1.0)
    def test_skills(self):
        self.assertTrue(any(k == trajectories.CHANGE_SKILL for k, _ in skills.mine(self.T)))
        v = skills.validate(5); self.assertGreater(v["success_with_skill"], v["success_without"])
    def test_offpolicy(self):
        r = offpolicy.evaluate(20_000)
        self.assertLess(abs(r["ips_estimate"] - r["candidate_true_value"]), abs(r["naive_offline_estimate"] - r["candidate_true_value"]))
    def test_selection(self):
        w = selection.winners_curse(200); self.assertGreater(w["mean_selected_dev_score"], w["mean_heldout_score"])
        self.assertEqual(selection.gate_exhaustive()[1], 0)
        self.assertFalse(selection.promotion_gate(320, 400, 400, 400, 1, True)[0])
    def test_forgetting(self):
        r = forgetting.experiment()
        self.assertLess(r["after_B_no_replay"]["task_A"], r["after_A"]["task_A"])
        self.assertGreater(r["after_B_replay_20pct"]["task_A"], r["after_B_no_replay"]["task_A"])
if __name__ == "__main__":
    unittest.main()
