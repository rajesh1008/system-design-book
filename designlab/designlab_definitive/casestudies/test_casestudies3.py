import unittest
from . import socagent, underwriting, sovereign

class Soc(unittest.TestCase):
    def test_tiered_never_auto_contains_critical(self):
        self.assertEqual(socagent.triage("tiered", n=50_000)["false_contain_critical"], 0)
    def test_review_everything_is_infeasible(self):
        self.assertEqual(socagent.triage("human_all", n=20_000)["mean_wait_min"], "unbounded")
    def test_injection(self):
        r = socagent.injection(n=2_000)
        self.assertEqual(r["evasions_structured"], 0); self.assertEqual(r["evasions_naive_parser"], r["injection_attempts"])

class Underwriting(unittest.TestCase):
    def test_proxy(self):
        r = underwriting.experiment(n=6_000)
        self.assertLess(r["with_area_code"]["adverse_impact_ratio"], r["without_area_code"]["adverse_impact_ratio"])
        self.assertEqual(r["letter_checks"]["exact"], "ok")
        self.assertEqual(sum(v == "ok" for v in r["letter_checks"].values()), 1)

class Sovereign(unittest.TestCase):
    def test_artefacts(self):
        r = sovereign.artefact_attacks()
        self.assertEqual(r["+ version floor"]["attacks_caught_of_4"], 4); self.assertTrue(all(v["genuine_accepted"] for v in r.values()))
    def test_spares(self):
        a = sovereign.availability(years=5, spares=(0, 1), repair_h=(72,))
        self.assertLess(a["repair 72h, N+1"], a["repair 72h, N+0"])

if __name__ == "__main__":
    unittest.main()
