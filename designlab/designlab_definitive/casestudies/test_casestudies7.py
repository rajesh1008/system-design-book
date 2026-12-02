import unittest
from . import sre, docproc, sdlc

class SRE(unittest.TestCase):
    def test_bounded_limits_harm(self):
        r = sre.run(incidents=2000)
        self.assertLess(r["bounded agent"]["harm_cell_minutes"], r["unbounded agent"]["harm_cell_minutes"] / 5)
        self.assertLess(r["bounded agent"]["mean_time_to_restore_min"], r["human only"]["mean_time_to_restore_min"])

class DocProc(unittest.TestCase):
    def test_rules_cut_errors_at_same_threshold(self):
        r = docproc.run(docs=5000)
        self.assertLess(r["rules, threshold 0.9"]["error_docs_in_stp_per_1000"], r["no rules, threshold 0.9"]["error_docs_in_stp_per_1000"])
        self.assertGreater(r["no rules, threshold 0.85"]["stp_share"], r["no rules, threshold 0.95"]["stp_share"])

class SDLC(unittest.TestCase):
    def test_gates_and_queue(self):
        r = sdlc.run(changes=5000)
        self.assertLess(r["agent gates + human review + canary"]["change_failure_rate"], r["agent gates only"]["change_failure_rate"])
        self.assertAlmostEqual(sdlc.erlang_c_wait(1.0, 2.0, 1), 0.5)   # M/M/1: Wq = rho/(mu-lam) = 0.5/1

if __name__ == "__main__":
    unittest.main()
